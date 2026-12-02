import contextlib
import csv
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from plano.logs import COLUNAS, abrir, exportar_csv, gravar, main, registrar_avaliacao


def linha_basica(**extra):
    base = {"timestamp_utc": "2026-12-02T12:00:00Z", "status": "ok", "input_text": "Leitura de notícia."}
    base.update(extra)
    return base


class GravarTest(unittest.TestCase):
    def test_abrir_cria_diretorio_e_tabela(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "novo" / "sub" / "logs.sqlite"
            con = abrir(db)
            try:
                cols = [r[1] for r in con.execute("PRAGMA table_info(geracao)")]
            finally:
                con.close()
            self.assertEqual(tuple(cols), COLUNAS)

    def test_gravar_devolve_id_e_serializa_json(self):
        with tempfile.TemporaryDirectory() as d:
            con = abrir(Path(d) / "logs.sqlite")
            try:
                cand = [{"codigo": "EF06LP01", "score": 1.5, "nota": "ação"}]
                i = gravar(con, linha_basica(candidate_codes=cand))
                bruto = con.execute("SELECT candidate_codes FROM geracao WHERE id = ?", (i,)).fetchone()[0]
            finally:
                con.close()
            self.assertEqual(i, 1)
            self.assertIn("ação", bruto)
            self.assertEqual(json.loads(bruto), cand)

    def test_gravar_coluna_desconhecida(self):
        with tempfile.TemporaryDirectory() as d:
            con = abrir(Path(d) / "logs.sqlite")
            try:
                with self.assertRaises(ValueError):
                    gravar(con, linha_basica(coluna_que_nao_existe=1))
            finally:
                con.close()

    def test_gravar_booleano_como_inteiro(self):
        with tempfile.TemporaryDirectory() as d:
            con = abrir(Path(d) / "logs.sqlite")
            try:
                i = gravar(con, linha_basica(bench_em_execucao=True, thinking=False))
                r = con.execute("SELECT bench_em_execucao, thinking FROM geracao WHERE id = ?", (i,)).fetchone()
            finally:
                con.close()
            self.assertEqual(r, (1, 0))

    def test_ausentes_ficam_nulos(self):
        with tempfile.TemporaryDirectory() as d:
            con = abrir(Path(d) / "logs.sqlite")
            try:
                i = gravar(con, linha_basica())
                r = con.execute("SELECT extracted_params, usable, peak_rss_mb FROM geracao WHERE id = ?", (i,)).fetchone()
            finally:
                con.close()
            self.assertEqual(r, (None, None, None))


class ExportarTest(unittest.TestCase):
    def test_exportar_csv(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "logs.sqlite"
            con = abrir(db)
            gravar(con, linha_basica())
            gravar(con, linha_basica(status="sem_candidatas"))
            con.close()
            saida = Path(d) / "logs.csv"
            self.assertEqual(exportar_csv(db, saida), 2)
            with saida.open(encoding="utf-8", newline="") as f:
                linhas = list(csv.reader(f))
            self.assertEqual(tuple(linhas[0]), COLUNAS)
            self.assertEqual(len(linhas), 3)


class AvaliarTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "logs.sqlite"
        con = abrir(self.db)
        self.id = gravar(con, linha_basica())
        con.close()

    def tearDown(self):
        self.tmp.cleanup()

    def ler(self):
        con = sqlite3.connect(self.db)
        try:
            return con.execute("SELECT usable, difficulty, comment FROM geracao WHERE id = ?", (self.id,)).fetchone()
        finally:
            con.close()

    def test_avaliar_grava_e_sobrescreve(self):
        registrar_avaliacao(self.db, self.id, True, 2, "bom")
        self.assertEqual(self.ler(), (1, 2, "bom"))
        registrar_avaliacao(self.db, self.id, False, 4, None)
        self.assertEqual(self.ler(), (0, 4, None))

    def test_avaliar_dificuldade_fora(self):
        for dificuldade in (0, 6):
            with self.subTest(dificuldade=dificuldade):
                with self.assertRaises(ValueError):
                    registrar_avaliacao(self.db, self.id, True, dificuldade, None)
        self.assertEqual(self.ler(), (None, None, None))

    def test_avaliar_so_geracao_ok(self):
        con = abrir(self.db)
        falha = gravar(con, linha_basica(status="sem_candidatas"))
        con.close()
        with self.assertRaises(ValueError) as cm:
            registrar_avaliacao(self.db, falha, True, 3, None)
        self.assertIn("sem_candidatas", str(cm.exception))
        con = sqlite3.connect(self.db)
        try:
            r = con.execute("SELECT usable, difficulty FROM geracao WHERE id = ?", (falha,)).fetchone()
        finally:
            con.close()
        self.assertEqual(r, (None, None))

    def test_avaliar_id_inexistente(self):
        with self.assertRaises(ValueError):
            registrar_avaliacao(self.db, 999, True, 3, None)

    def test_main_avaliar_usavel_invalido_sai_2(self):
        with contextlib.redirect_stderr(io.StringIO()):
            codigo = main(
                ["avaliar", "--db", str(self.db), "--id", str(self.id), "--usavel", "talvez", "--dificuldade", "3"]
            )
        self.assertEqual(codigo, 2)
        self.assertEqual(self.ler(), (None, None, None))

    def test_main_avaliar_ok(self):
        with contextlib.redirect_stdout(io.StringIO()):
            codigo = main(
                ["avaliar", "--db", str(self.db), "--id", str(self.id), "--usavel", "sim", "--dificuldade", "1",
                 "--comentario", "usou direto"]
            )
        self.assertEqual(codigo, 0)
        self.assertEqual(self.ler(), (1, 1, "usou direto"))

    def test_main_avaliar_comentario_pelo_stdin(self):
        from unittest import mock
        with contextlib.redirect_stdout(io.StringIO()), mock.patch("sys.stdin", io.StringIO("usou direto\ncom ajuste")):
            codigo = main(
                ["avaliar", "--db", str(self.db), "--id", str(self.id), "--usavel", "sim", "--dificuldade", "2",
                 "--comentario-stdin"]
            )
        self.assertEqual(codigo, 0)
        self.assertEqual(self.ler(), (1, 2, "usou direto\ncom ajuste"))

    def test_main_avaliar_stdin_vazio_grava_nulo(self):
        from unittest import mock
        with contextlib.redirect_stdout(io.StringIO()), mock.patch("sys.stdin", io.StringIO("  ")):
            main(["avaliar", "--db", str(self.db), "--id", str(self.id), "--usavel", "nao", "--dificuldade", "4",
                  "--comentario-stdin"])
        self.assertEqual(self.ler(), (0, 4, None))

    def test_main_exportar_banco_inexistente_sai_3(self):
        with contextlib.redirect_stderr(io.StringIO()):
            codigo = main(["exportar", "--db", str(Path(self.tmp.name) / "nada.sqlite"), "--saida", "/dev/null"])
        self.assertEqual(codigo, 3)


if __name__ == "__main__":
    unittest.main()
