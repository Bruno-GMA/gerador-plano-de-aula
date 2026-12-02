import sqlite3
import tempfile
import unittest
from pathlib import Path

from plano.bncc import blob_sha1, build_db, extract, ler_versao

FIXTURE = {
    "dados": [
        {
            "codigo": "EF06LP01",
            "documento": "bncc-2018",
            "texto": "Reconhecer a impossibilidade de uma neutralidade absoluta.",
            "componente": "ef-comp-lp",
            "anos": [6],
            "organizacao": {
                "tipo": "campo_pratica",
                "campos_atuacao": ["campo-jornalistico"],
                "pratica_linguagem": "prat-leitura",
            },
            "objetos_conhecimento": ["oc-a", "oc-b"],
            "vigencia": {"status": "vigente"},
        },
        {
            "codigo": "EF69LP03",
            "documento": "bncc-2018",
            "texto": "Identificar o fato central em notícias.",
            "anos": [6, 7, 8, 9],
            "organizacao": {"campos_atuacao": ["x"], "pratica_linguagem": "prat-leitura"},
            "objetos_conhecimento": ["oc-c"],
        },
    ],
    "contextos_organizacao": [
        {"id": "campo-jornalistico", "nome": "Campo jornalístico/midiático"},
        {"id": "prat-leitura", "nome": "Leitura"},
        {"id": "oc-a", "nome": "Objeto A"},
        {"id": "oc-b", "nome": "Objeto B"},
    ],
    "outro": [
        {"codigo": "EF69LP50", "documento": "bncc-2018", "texto": "Só do 9º.", "anos": [9]},
        {"codigo": "EF35LP01", "documento": "bncc-2018", "texto": "Fora do recorte.", "anos": [3]},
    ],
}


class ExtractTest(unittest.TestCase):
    def test_seleciona_6_e_7_anos_de_lp(self):
        codigos = [r["codigo"] for r in extract(FIXTURE)]
        self.assertEqual(codigos, ["EF06LP01", "EF69LP03"])

    def test_ignora_outros_documentos(self):
        dado = {"x": [{"codigo": "EF06LP01", "documento": "outro", "texto": "t", "anos": [6]}]}
        self.assertEqual(extract(dado), [])

    def test_campos_minimos(self):
        r = extract(FIXTURE)[0]
        self.assertEqual(r["ano"], "6")
        self.assertEqual(r["pratica_de_linguagem"], "Leitura")
        self.assertEqual(r["campo_de_atuacao"], "Campo jornalístico/midiático")
        self.assertEqual(r["objeto_de_conhecimento"], "Objeto A; Objeto B")
        self.assertEqual(r["descricao_oficial"], "Reconhecer a impossibilidade de uma neutralidade absoluta.")
        self.assertEqual(r["vigencia"], "vigente")

    def test_nome_ausente_cai_no_id(self):
        r = extract(FIXTURE)[1]
        self.assertEqual(r["codigo"], "EF69LP03")
        self.assertEqual(r["objeto_de_conhecimento"], "oc-c")
        self.assertEqual(r["campo_de_atuacao"], "x")
        self.assertEqual(r["pratica_de_linguagem"], "Leitura")


class BuildDbTest(unittest.TestCase):
    def test_grava_tabela_e_retorna_contagem(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "ef.json"
            import json

            src.write_text(json.dumps(FIXTURE), encoding="utf-8")
            db = Path(d) / "bncc.sqlite"
            self.assertEqual(build_db(src, db), 2)
            con = sqlite3.connect(db)
            try:
                rows = con.execute(
                    "SELECT codigo, ano, descricao_oficial FROM habilidade ORDER BY codigo"
                ).fetchall()
            finally:
                con.close()
            self.assertEqual(rows[0][0], "EF06LP01")
            self.assertEqual(rows[1][1], "6,7,8,9")

    def test_reimportar_substitui_em_vez_de_duplicar(self):
        with tempfile.TemporaryDirectory() as d:
            import json

            src = Path(d) / "ef.json"
            src.write_text(json.dumps(FIXTURE), encoding="utf-8")
            db = Path(d) / "bncc.sqlite"
            build_db(src, db)
            build_db(src, db)
            con = sqlite3.connect(db)
            try:
                n = con.execute("SELECT COUNT(*) FROM habilidade").fetchone()[0]
            finally:
                con.close()
            self.assertEqual(n, 2)


class VersaoTest(unittest.TestCase):
    def banco(self, d, versao=None):
        import json

        src = Path(d) / "ef.json"
        src.write_text(json.dumps(FIXTURE), encoding="utf-8")
        db = Path(d) / "bncc.sqlite"
        build_db(src, db, versao=versao)
        return db

    def test_blob_sha1_igual_ao_git(self):
        with tempfile.TemporaryDirectory() as d:
            arq = Path(d) / "a.txt"
            arq.write_bytes(b"abc\n")
            self.assertEqual(blob_sha1(arq), "8baef1b4abc478178b004d62031cf7fe6db6f903")

    def test_meta_com_versao(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(ler_versao(self.banco(d, "dados-2026.08")), "dados-2026.08")

    def test_meta_sem_versao_usa_hash(self):
        with tempfile.TemporaryDirectory() as d:
            v = ler_versao(self.banco(d))
            self.assertEqual(len(v), 12)
            int(v, 16)

    def test_banco_sem_meta(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "velho.sqlite"
            con = sqlite3.connect(db)
            con.execute("CREATE TABLE habilidade (codigo TEXT)")
            con.commit()
            con.close()
            self.assertIsNone(ler_versao(db))


if __name__ == "__main__":
    unittest.main()
