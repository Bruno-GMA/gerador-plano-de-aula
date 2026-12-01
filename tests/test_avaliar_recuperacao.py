import contextlib
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from plano import recuperacao
from plano.avaliar_recuperacao import avaliar, main as main_avaliar, validar_exemplos
from plano.bncc import build_db
from plano.recuperacao import Habilidade, Indice
from tests.test_bncc_import import FIXTURE

H = [
    Habilidade(
        "EF06LP02",
        frozenset({6}),
        "Estabelecer relação entre os gêneros jornalísticos, compreendendo a centralidade da notícia.",
    ),
    Habilidade("EF67LP09", frozenset({6, 7}), "Planejar notícia impressa e para circulação em outras mídias."),
    Habilidade("EF07LP07", frozenset({7}), "Identificar a estrutura básica da oração: sujeito e predicado."),
    Habilidade("EF69LP53", frozenset({6, 7, 8, 9}), "Ler em voz alta textos literários, contos e poemas."),
]

EX1 = {"texto": "gêneros jornalísticos centralidade", "turma": "6º ano", "codigos": ["EF06LP02"]}
EX2 = {
    "texto": "planejar notícia impressa circulação mídias",
    "turma": "6º ano",
    "codigos": ["EF67LP09", "EF06LP02"],
}


def banco(d: str) -> Path:
    src = Path(d) / "ef.json"
    src.write_text(json.dumps(FIXTURE), encoding="utf-8")
    db = Path(d) / "bncc.sqlite"
    build_db(src, db)
    return db


class AvaliarTest(unittest.TestCase):
    def setUp(self):
        self.indice = Indice(H)

    def test_recall_e_algum(self):
        r = avaliar(self.indice, [EX1, EX2], ks=[1, 2])
        self.assertEqual(r["n"], 2)
        self.assertEqual(r["ks"][1]["recall"], 0.75)
        self.assertEqual(r["ks"][1]["algum"], 1.0)
        self.assertEqual(r["ks"][2]["recall"], 1.0)

    def test_sem_candidatas_conta_como_zero(self):
        ex = {"texto": "xyzw qwerty", "turma": "6º ano", "codigos": ["EF06LP02"]}
        r = avaliar(self.indice, [ex], ks=[1])
        self.assertEqual(r["ks"][1], {"recall": 0.0, "algum": 0.0})
        self.assertEqual(len(r["falhas"]), 1)

    def test_falhas_trazem_o_que_faltou(self):
        r = avaliar(self.indice, [EX2], ks=[1])
        self.assertEqual(len(r["falhas"]), 1)
        self.assertEqual(r["falhas"][0]["faltando"], ["EF06LP02"])
        self.assertEqual(r["falhas"][0]["texto"], EX2["texto"])

    def test_sem_falhas_quando_tudo_acerta(self):
        self.assertEqual(avaliar(self.indice, [EX1], ks=[1])["falhas"], [])


class ValidarTest(unittest.TestCase):
    def setUp(self):
        self.indice = Indice(H)

    def test_validar_codigo_desconhecido(self):
        ex = {"texto": "notícia", "turma": "6º ano", "codigos": ["EF00LP00"]}
        with self.assertRaises(ValueError) as cm:
            validar_exemplos(self.indice, [EX1, ex])
        self.assertIn("exemplo 1", str(cm.exception))
        self.assertIn("EF00LP00", str(cm.exception))

    def test_validar_codigo_de_outro_ano(self):
        ex = {"texto": "oração", "turma": "6º ano", "codigos": ["EF07LP07"]}
        with self.assertRaises(ValueError):
            validar_exemplos(self.indice, [ex])

    def test_validar_texto_vazio(self):
        with self.assertRaises(ValueError):
            validar_exemplos(self.indice, [{"texto": " ", "turma": "6º ano", "codigos": ["EF06LP02"]}])

    def test_validar_codigos_vazios(self):
        with self.assertRaises(ValueError):
            validar_exemplos(self.indice, [{"texto": "notícia", "turma": "6º ano", "codigos": []}])

    def test_validar_turma_invalida(self):
        with self.assertRaises(ValueError):
            validar_exemplos(self.indice, [{"texto": "notícia", "turma": "9º ano", "codigos": ["EF06LP02"]}])

    def test_validar_codigos_repetidos(self):
        ex = {"texto": "notícia", "turma": "6º ano", "codigos": ["EF06LP02", "EF06LP02"]}
        with self.assertRaises(ValueError) as cm:
            validar_exemplos(self.indice, [ex])
        self.assertIn("repetidos", str(cm.exception))

    def test_exemplos_validos_passam(self):
        validar_exemplos(self.indice, [EX1, EX2])


class MainTest(unittest.TestCase):
    def test_main_avaliar_imprime_recall(self):
        with tempfile.TemporaryDirectory() as d:
            db = banco(d)
            ex = Path(d) / "exemplos.json"
            ex.write_text(
                json.dumps(
                    [{"texto": "campo jornalístico leitura", "turma": "6º ano", "codigos": ["EF06LP01"]}]
                ),
                encoding="utf-8",
            )
            saida = io.StringIO()
            with contextlib.redirect_stdout(saida):
                codigo = main_avaliar(["--db", str(db), "--exemplos", str(ex)])
            self.assertEqual(codigo, 0)
            self.assertIn("recall@5=", saida.getvalue())

    def test_main_avaliar_exemplo_invalido_sai_com_2(self):
        with tempfile.TemporaryDirectory() as d:
            db = banco(d)
            ex = Path(d) / "exemplos.json"
            ex.write_text(json.dumps([{"texto": "x", "turma": "6º ano", "codigos": ["EF00LP00"]}]), encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main_avaliar(["--db", str(db), "--exemplos", str(ex)]), 2)

    def test_main_recuperacao_banco_inexistente_sai_com_3(self):
        with tempfile.TemporaryDirectory() as d:
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(
                    recuperacao.main(["--db", str(Path(d) / "nao-existe.sqlite"), "--turma", "6º ano", "--texto", "notícia"]),
                    3,
                )

    def test_main_recuperacao_banco_sem_tabela_sai_com_3(self):
        with tempfile.TemporaryDirectory() as d:
            vazio = Path(d) / "vazio.sqlite"
            sqlite3.connect(vazio).close()
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(
                    recuperacao.main(["--db", str(vazio), "--turma", "6º ano", "--texto", "notícia"]), 3
                )

    def test_main_avaliar_banco_inexistente_sai_com_3(self):
        with tempfile.TemporaryDirectory() as d:
            ex = Path(d) / "exemplos.json"
            ex.write_text("[]", encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main_avaliar(["--db", str(Path(d) / "x.sqlite"), "--exemplos", str(ex)]), 3)

    def test_main_avaliar_arquivo_de_exemplos_inexistente_sai_com_3(self):
        with tempfile.TemporaryDirectory() as d:
            db = banco(d)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main_avaliar(["--db", str(db), "--exemplos", str(Path(d) / "nada.json")]), 3)

    def test_main_avaliar_json_invalido_sai_com_2(self):
        with tempfile.TemporaryDirectory() as d:
            db = banco(d)
            ex = Path(d) / "exemplos.json"
            ex.write_text("{nao e json", encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main_avaliar(["--db", str(db), "--exemplos", str(ex)]), 2)

    def test_main_recuperacao_grava_saida(self):
        with tempfile.TemporaryDirectory() as d:
            db = banco(d)
            saida_json = Path(d) / "cand.json"
            with contextlib.redirect_stdout(io.StringIO()):
                codigo = recuperacao.main(
                    ["--db", str(db), "--turma", "6º ano", "--texto", "campo jornalístico", "--saida", str(saida_json)]
                )
            self.assertEqual(codigo, 0)
            gravado = json.loads(saida_json.read_text(encoding="utf-8"))
            self.assertEqual(gravado["EF06LP01"], FIXTURE["dados"][0]["texto"])

    def test_main_recuperacao_sem_casamento_sai_com_1(self):
        with tempfile.TemporaryDirectory() as d:
            db = banco(d)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(
                    recuperacao.main(["--db", str(db), "--turma", "6º ano", "--texto", "xyzw qwerty"]), 1
                )

    def test_main_recuperacao_turma_invalida_sai_com_2(self):
        with tempfile.TemporaryDirectory() as d:
            db = banco(d)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(
                    recuperacao.main(["--db", str(db), "--turma", "9º ano", "--texto", "notícia"]), 2
                )


if __name__ == "__main__":
    unittest.main()
