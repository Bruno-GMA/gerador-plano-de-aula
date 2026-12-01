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


if __name__ == "__main__":
    unittest.main()
