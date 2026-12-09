import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from plano import gerar as cli
from tests.fake_llama_server import ServidorFalso, trechos_de_conteudo
from tests.test_llama import porta_fechada
from tests.test_pipeline import PROPS, TEXTO, UNIDADE, Ambiente


class MainTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.amb = Ambiente(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def rodar(self, url: str, *extra: str, bncc: Path | None = None) -> tuple[int, str, str]:
        argv = [
            "--template", "plano-unidade-neopolis", "--turma", "6º ano", "--etapa", "2º bimestre",
            "--texto", TEXTO, "--url", url, "--bncc-db", str(bncc or self.amb.bncc),
            "--logs-db", str(self.amb.logs), *extra,
        ]
        out, err = io.StringIO(), io.StringIO()
        cfg_padrao = self.amb.config(url)
        # o CLI usa os caminhos do host; nos testes, /proc, build-info e app vêm do ambiente falso
        with mock.patch.object(cli, "_config_do_host", lambda **kw: cfg_padrao.__class__(**{**cfg_padrao.__dict__, **kw})):
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                codigo = cli.main(argv)
        return codigo, out.getvalue(), err.getvalue()

    def test_main_ok_imprime_plano_e_log(self):
        with ServidorFalso(trechos_de_conteudo(json.dumps(UNIDADE)), props=PROPS) as srv:
            codigo, out, _ = self.rodar(srv.url)
        self.assertEqual(codigo, 0)
        self.assertIn("EF06LP01", out)
        self.assertIn("Registro de adaptação", out)
        self.assertIn("log: 1", out)

    def test_main_sem_candidatas_sai_1(self):
        argv_texto = ("--texto", "xyzw qwerty")
        with ServidorFalso(trechos_de_conteudo("{}"), props=PROPS) as srv:
            codigo, _, err = self.rodar(srv.url, *argv_texto)
        self.assertEqual(codigo, 1)
        self.assertIn("log:", err)

    def test_main_entrada_invalida_sai_2(self):
        codigo, _, err = self.rodar(porta_fechada(), "--turma", "9º ano")
        self.assertEqual(codigo, 2)
        self.assertTrue(err)
        self.assertEqual(self.amb.linhas(), [])

    def test_main_servidor_fora_sai_3(self):
        codigo, _, _ = self.rodar(porta_fechada())
        self.assertEqual(codigo, 3)
        self.assertEqual(self.amb.linhas()[0]["status"], "erro_servidor")

    def test_main_banco_bncc_inexistente_sai_3(self):
        codigo, _, _ = self.rodar(porta_fechada(), bncc=Path(self.tmp.name) / "nao-existe.sqlite")
        self.assertEqual(codigo, 3)
        self.assertEqual(self.amb.linhas(), [])


class StreamJsonTest(unittest.TestCase):
    TEXTO_ESPECIAL = 'Leitura de "notícia"\ncom aspas e acentos no campo jornalístico'

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.amb = Ambiente(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def rodar(self, url: str, *extra: str, stdin: str = TEXTO_ESPECIAL, capturar: list | None = None):
        argv = [
            "--template", "plano-unidade-neopolis", "--turma", "6º ano", "--etapa", "2º bimestre",
            "--url", url, "--bncc-db", str(self.amb.bncc), "--logs-db", str(self.amb.logs), *extra,
        ]
        out, err = io.StringIO(), io.StringIO()
        cfg_padrao = self.amb.config(url)

        def config(**kw):
            if capturar is not None:
                capturar.append(kw)
            return cfg_padrao.__class__(**{**cfg_padrao.__dict__, **kw})

        with mock.patch.object(cli, "_config_do_host", config), mock.patch("sys.stdin", io.StringIO(stdin)):
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                codigo = cli.main(argv)
        return codigo, out.getvalue(), err.getvalue()

    def test_stream_json_emite_ndjson_e_fim(self):
        with ServidorFalso(trechos_de_conteudo(json.dumps(UNIDADE)), props=PROPS) as srv:
            codigo, out, _ = self.rodar(srv.url, "--stream-json", "--texto-stdin")
        eventos = [json.loads(l) for l in out.splitlines()]
        self.assertEqual(codigo, 0)
        self.assertEqual(eventos[0]["tipo"], "candidatas")
        self.assertEqual(eventos[-1]["tipo"], "fim")
        self.assertEqual(eventos[-1]["status"], "ok")
        self.assertEqual(eventos[-1]["log_id"], 1)
        self.assertEqual(eventos[-1]["plano"]["habilidades"][0]["codigo"], "EF06LP01")
        self.assertIn("avisos", eventos[-1])
        self.assertEqual(self.amb.linhas()[0]["input_text"], self.TEXTO_ESPECIAL)

    def test_stream_json_entrada_invalida_emite_fim(self):
        codigo, out, _ = self.rodar(porta_fechada(), "--stream-json", "--texto-stdin", "--turma", "9º ano")
        fim = json.loads(out.splitlines()[-1])
        self.assertEqual(codigo, 2)
        self.assertEqual((fim["tipo"], fim["status"], fim["log_id"], fim["plano"]),
                         ("fim", "entrada_invalida", None, None))
        self.assertNotIn("notícia", fim["erro"])

    def test_stream_json_banco_inexistente_emite_fim(self):
        codigo, out, _ = self.rodar(porta_fechada(), "--stream-json", "--texto-stdin",
                                    "--bncc-db", str(Path(self.tmp.name) / "nao-existe.sqlite"))
        fim = json.loads(out.splitlines()[-1])
        self.assertEqual(codigo, 3)
        self.assertEqual((fim["status"], fim["log_id"]), ("erro_servidor", None))
        # a mensagem diz qual banco e o caminho absoluto: foi o que faltou no deploy (caminho relativo errado)
        self.assertIn("banco da BNCC", fim["erro"])
        self.assertIn(str((Path(self.tmp.name) / "nao-existe.sqlite").resolve()), fim["erro"])

    def test_stream_json_banco_de_logs_inacessivel_emite_fim(self):
        bloqueio = Path(self.tmp.name) / "arquivo"
        bloqueio.write_text("x")  # o "diretório" dos logs é um arquivo: não dá para criar o banco
        codigo, out, err = self.rodar(porta_fechada(), "--stream-json", "--texto-stdin",
                                      "--logs-db", str(bloqueio / "logs.sqlite"))
        fim = json.loads(out.splitlines()[-1])
        self.assertEqual(codigo, 3)
        self.assertIn("banco de logs", fim["erro"])
        self.assertIn(str(bloqueio / "logs.sqlite"), fim["erro"])
        self.assertIn("banco de logs", err)

    def test_flags_de_host_chegam_ao_config(self):
        kws = []
        self.rodar(porta_fechada(), "--texto-stdin", "--host", "vps-x", "--proc-root", "/x",
                   "--bench-lock", "/y", "--build-info", "/z.json", capturar=kws)
        kw = kws[0]
        self.assertEqual((kw["host"], kw["proc_root"], kw["bench_lock"], kw["build_info"]),
                         ("vps-x", Path("/x"), Path("/y"), Path("/z.json")))

    def test_texto_e_texto_stdin_exclusivos(self):
        with self.assertRaises(SystemExit):
            self.rodar(porta_fechada(), "--texto", "x", "--texto-stdin")


if __name__ == "__main__":
    unittest.main()
