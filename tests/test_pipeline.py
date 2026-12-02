import dataclasses
import fcntl
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

from plano.bncc import build_db
from plano.pipeline import Config, Entrada, EntradaInvalida, bench_em_execucao, gerar, modelo_e_quant
from tests.fake_llama_server import ServidorFalso, trechos_de_conteudo
from tests.test_bncc_import import FIXTURE
from tests.test_llama import TIMINGS, porta_fechada
from tests.test_processo import processo

PROPS = {
    "model_path": "/srv/gerador/models/Qwen3.5-2B-Q4_0.gguf",
    "default_generation_settings": {"n_ctx": 4096},
    "build_info": "b12670-239242322",
}
TEXTO = "Leitura no campo jornalístico ao longo do bimestre."
UNIDADE = {
    "habilidades": ["EF06LP01"],
    "especificacoes": "Passos curtos.",
    "metodologia": "Leitura guiada.",
    "atividades_avaliacoes": "Roda de leitura.",
    "recursos_didaticos": "Jornais.",
    "referencias": "BNCC.",
    "registro_adaptacao": "Textos mais curtos para quem precisa.",
}


class Ambiente:
    """Banco da BNCC (FIXTURE), /proc falso com um llama-server, build-info e diretório do app com VERSION."""

    def __init__(self, d: str, com_llama: bool = True):
        raiz = Path(d)
        src = raiz / "ef.json"
        src.write_text(json.dumps(FIXTURE), encoding="utf-8")
        self.bncc = raiz / "bncc.sqlite"
        build_db(src, self.bncc, versao="teste")
        self.logs = raiz / "dados" / "logs.sqlite"
        self.proc = raiz / "proc"
        self.proc.mkdir()
        if com_llama:
            processo(self.proc, 4242, "llama-server", ["llama-server", "-t", "2", "--reasoning-budget", "0"], 2_516_582)
        self.build_info = raiz / "build-info.json"
        self.build_info.write_text(json.dumps({"commit": "abc123"}))
        self.app = raiz / "app"
        self.app.mkdir()
        (self.app / "VERSION").write_text("deadbeef\n")

    def config(self, url: str) -> Config:
        return Config(
            url=url, bncc_db=self.bncc, logs_db=self.logs, proc_root=self.proc, build_info=self.build_info,
            bench_lock=self.app / "nao-existe.lock", app_dir=self.app,
        )

    def linhas(self) -> list[dict]:
        if not self.logs.exists():
            return []
        con = sqlite3.connect(self.logs)
        con.row_factory = sqlite3.Row
        try:
            return [dict(r) for r in con.execute("SELECT * FROM geracao ORDER BY id")]
        finally:
            con.close()


class AuxiliaresTest(unittest.TestCase):
    def test_modelo_e_quant(self):
        self.assertEqual(modelo_e_quant("/m/Qwen3.5-2B-Q4_0.gguf"), ("Qwen3.5-2B", "Q4_0"))
        self.assertEqual(modelo_e_quant("/m/Qwen3.5-4B-Q4_K_M.gguf"), ("Qwen3.5-4B", "Q4_K_M"))
        self.assertEqual(modelo_e_quant("/m/modelo-sem-quant.gguf"), ("modelo-sem-quant", None))

    def test_bench_lock_inexistente_e_ocupado(self):
        with tempfile.TemporaryDirectory() as d:
            lock = Path(d) / "bench.lock"
            self.assertFalse(bench_em_execucao(lock))
            self.assertFalse(lock.exists())
            lock.touch()
            self.assertFalse(bench_em_execucao(lock))
            fd = os.open(lock, os.O_RDWR)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX)
                self.assertTrue(bench_em_execucao(lock))
            finally:
                os.close(fd)


class GerarTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.amb = Ambiente(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def entrada(self, **extra):
        base = dict(template="plano-unidade-neopolis", turma="6º ano", texto=TEXTO, etapa="2º bimestre")
        base.update(extra)
        return Entrada(**base)

    def test_gera_e_grava_linha_ok(self):
        trechos = trechos_de_conteudo(json.dumps(UNIDADE, ensure_ascii=False), timings=TIMINGS)
        with ServidorFalso(trechos, props=PROPS) as srv:
            r = gerar(self.entrada(), self.amb.config(srv.url))
        self.assertEqual(r.status, "ok", r.erro)
        self.assertEqual(r.plano["habilidades"][0]["codigo"], "EF06LP01")
        self.assertEqual(r.plano["habilidades"][0]["descricao_oficial"], FIXTURE["dados"][0]["texto"])
        (linha,) = self.amb.linhas()
        self.assertEqual(linha["id"], r.log_id)
        esperado = {
            "status": "ok", "template_id": "plano-unidade-neopolis/v1", "turma": "6º ano", "etapa": "2º bimestre",
            "periodo": None, "input_text": TEXTO, "extracted_params": None, "model": "Qwen3.5-2B",
            "quantization": "Q4_0", "llamacpp_commit": "abc123", "ctx_size": 4096, "threads": 2, "thinking": 0,
            "bncc_versao": "teste", "app_commit": "deadbeef", "bench_em_execucao": 0, "prompt_tokens": 12,
            "gen_tokens": 5, "tokens_per_s": 11.5,
        }
        for chave, valor in esperado.items():
            with self.subTest(coluna=chave):
                self.assertEqual(linha[chave], valor)
        self.assertEqual(json.loads(linha["chosen_codes"]), ["EF06LP01"])
        self.assertIn("EF06LP01", [c["codigo"] for c in json.loads(linha["candidate_codes"])])
        for coluna in ("peak_rss_mb", "ttft_ms", "total_ms", "loadavg_1m", "host", "timestamp_utc", "output_json"):
            with self.subTest(coluna=coluna):
                self.assertIsNotNone(linha[coluna])
        self.assertEqual(linha["peak_rss_mb"], round(2_516_582 / 1024, 1))
        enum = srv.requisicoes[0]["response_format"]["json_schema"]["schema"]["properties"]["habilidades"]["items"]
        self.assertEqual(enum["enum"], [c["codigo"] for c in json.loads(linha["candidate_codes"])])

    def test_sem_candidatas_grava_e_nao_chama_o_modelo(self):
        with ServidorFalso(trechos_de_conteudo("{}"), props=PROPS) as srv:
            r = gerar(self.entrada(texto="xyzw qwerty"), self.amb.config(srv.url))
        self.assertEqual(r.status, "sem_candidatas")
        self.assertEqual(srv.requisicoes, [])
        (linha,) = self.amb.linhas()
        self.assertEqual(linha["status"], "sem_candidatas")
        self.assertEqual(linha["input_text"], "xyzw qwerty")

    def test_saida_invalida(self):
        with ServidorFalso(trechos_de_conteudo("{quebrado"), props=PROPS) as srv:
            r = gerar(self.entrada(), self.amb.config(srv.url))
        self.assertEqual(r.status, "saida_invalida")
        self.assertIsNone(r.plano)
        (linha,) = self.amb.linhas()
        self.assertEqual(linha["output_json"], "{quebrado")
        self.assertTrue(linha["erro"])

    def test_saida_que_nao_e_objeto(self):
        with ServidorFalso(trechos_de_conteudo("[1, 2]"), props=PROPS) as srv:
            r = gerar(self.entrada(), self.amb.config(srv.url))
        self.assertEqual(r.status, "saida_invalida")

    def test_servidor_fora_do_ar(self):
        r = gerar(self.entrada(), self.amb.config(porta_fechada()))
        self.assertEqual(r.status, "erro_servidor")
        (linha,) = self.amb.linhas()
        self.assertEqual(linha["status"], "erro_servidor")
        self.assertTrue(linha["erro"])

    def test_servidor_cai_no_meio_do_stream(self):
        with ServidorFalso([json.dumps({"choices": [{"delta": {"content": '{"habil'}}]})], props=PROPS) as srv:
            r = gerar(self.entrada(), self.amb.config(srv.url))
        self.assertEqual(r.status, "erro_servidor")
        (linha,) = self.amb.linhas()
        self.assertEqual(linha["status"], "erro_servidor")

    def test_benchmark_que_comeca_durante_a_geracao_e_marcado(self):
        lock = self.amb.app / "bench.lock"
        lock.touch()
        segurando = []

        def bench_comeca():
            fd = os.open(lock, os.O_RDWR)
            fcntl.flock(fd, fcntl.LOCK_EX)
            segurando.append(fd)

        cfg = self.amb.config("x")
        trechos = trechos_de_conteudo(json.dumps(UNIDADE))
        with ServidorFalso(trechos, props=PROPS, ao_receber=bench_comeca) as srv:
            cfg = cfg.__class__(**{**cfg.__dict__, "url": srv.url, "bench_lock": lock})
            try:
                r = gerar(self.entrada(), cfg)
            finally:
                for fd in segurando:
                    os.close(fd)
        self.assertEqual(r.status, "ok", r.erro)
        self.assertEqual(self.amb.linhas()[0]["bench_em_execucao"], 1)

    def test_entrada_invalida_nao_grava(self):
        casos = [
            dict(template="plano-semanal-penedo", etapa=None),  # falta o período
            dict(template="modelo-que-nao-existe"),
            dict(turma="8º ano"),
            dict(texto="   "),
        ]
        for caso in casos:
            with self.subTest(caso=caso):
                with self.assertRaises(EntradaInvalida):
                    gerar(self.entrada(**caso), self.amb.config(porta_fechada()))
        self.assertEqual(self.amb.linhas(), [])

    def test_semanal_registra_aparados(self):
        semanal = {"habilidades": ["EF06LP01"], "desdobramentos": "d" * 80, "resultado_avaliacao": "Entrega."}
        with ServidorFalso(trechos_de_conteudo(json.dumps(semanal)), props=PROPS) as srv:
            r = gerar(
                self.entrada(template="plano-semanal-penedo", etapa=None, periodo="30/11 a 04/12"),
                self.amb.config(srv.url),
            )
        self.assertEqual(r.status, "ok", r.erro)
        (linha,) = self.amb.linhas()
        self.assertEqual(linha["periodo"], "30/11 a 04/12")
        self.assertIsNone(linha["etapa"])
        self.assertEqual(json.loads(linha["aparados"]), ["desdobramentos"])
        self.assertLessEqual(len(json.loads(linha["output_final_json"])["desdobramentos"]), 60)
        self.assertTrue(r.avisos)

    def test_sem_llama_server_no_proc(self):
        amb = Ambiente(tempfile.mkdtemp(dir=self.tmp.name), com_llama=False)
        with ServidorFalso(trechos_de_conteudo(json.dumps(UNIDADE)), props=PROPS) as srv:
            r = gerar(self.entrada(), amb.config(srv.url))
        self.assertEqual(r.status, "ok", r.erro)
        (linha,) = amb.linhas()
        self.assertIsNone(linha["threads"])
        self.assertIsNone(linha["thinking"])
        self.assertIsNone(linha["peak_rss_mb"])
        self.assertIsNone(linha["prompt_tokens"])  # stream sem timings: nulo, sem estimativa


class EventosTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.amb = Ambiente(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def entrada(self, **extra):
        base = dict(template="plano-unidade-neopolis", turma="6º ano", texto=TEXTO, etapa="2º bimestre")
        base.update(extra)
        return Entrada(**base)

    def test_gerar_emite_candidatas_e_trechos(self):
        eventos = []
        trechos = trechos_de_conteudo(json.dumps(UNIDADE, ensure_ascii=False), timings=TIMINGS)
        with ServidorFalso(trechos, props=PROPS) as srv:
            r = gerar(self.entrada(), self.amb.config(srv.url), ao_evento=eventos.append)
        self.assertEqual(r.status, "ok", r.erro)
        (linha,) = self.amb.linhas()
        self.assertEqual(eventos[0]["tipo"], "candidatas")
        self.assertEqual([h["codigo"] for h in eventos[0]["habilidades"]],
                         [c["codigo"] for c in json.loads(linha["candidate_codes"])])
        self.assertTrue(all(h["descricao_oficial"] for h in eventos[0]["habilidades"]))
        trechos_ev = eventos[1:]
        self.assertTrue(trechos_ev and all(e["tipo"] == "trecho" for e in trechos_ev))
        self.assertEqual("".join(e["texto"] for e in trechos_ev), linha["output_json"])

    def test_gerar_sem_candidatas_nao_emite_eventos(self):
        eventos = []
        with ServidorFalso(trechos_de_conteudo("{}"), props=PROPS) as srv:
            r = gerar(self.entrada(texto="xyzw qwerty"), self.amb.config(srv.url), ao_evento=eventos.append)
        self.assertEqual(r.status, "sem_candidatas")
        self.assertEqual(eventos, [])

    def test_plano_final_marca_campos_aparados(self):
        semanal = {"habilidades": ["EF06LP01"], "desdobramentos": "x" * 80, "resultado_avaliacao": "Ok."}
        with ServidorFalso(trechos_de_conteudo(json.dumps(semanal)), props=PROPS) as srv:
            r = gerar(self.entrada(template="plano-semanal-penedo", etapa=None, periodo="30/11 a 04/12"),
                      self.amb.config(srv.url))
        self.assertEqual(r.status, "ok", r.erro)
        campos = {c["campo"]: c for c in r.plano["campos"]}
        self.assertTrue(campos["desdobramentos"]["aparado"])
        self.assertFalse(campos["resultado_avaliacao"]["aparado"])

    def test_config_host_sobrescreve_hostname(self):
        cfg = dataclasses.replace(self.amb.config(porta_fechada()), host="vps-x")
        gerar(self.entrada(), cfg)
        (linha,) = self.amb.linhas()
        self.assertEqual(linha["host"], "vps-x")


if __name__ == "__main__":
    unittest.main()
