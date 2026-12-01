import json
import os
import tempfile
import unittest
from pathlib import Path

from plano.bncc import build_db
from plano.recuperacao import Habilidade, Indice, SemCandidatas, ano_da_turma, tokens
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


def codigos(candidatas):
    return [c.codigo for c in candidatas]


class TokensTest(unittest.TestCase):
    def test_tokens_sem_acento_e_minusculas(self):
        self.assertEqual(tokens("NOTÍCIA Jornais"), ["noticia", "jornal"])

    def test_tokens_descarta_stopwords_e_palavras_curtas(self):
        self.assertEqual(tokens("a turma vai ler os textos de aula"), ["ler", "texto"])

    def test_tokens_plural(self):
        self.assertEqual(tokens("relações"), ["relacao"])
        self.assertEqual(tokens("contos"), ["conto"])
        self.assertEqual(tokens("flores"), ["flor"])

    def test_tokens_plural_de_palavras_reais_da_bncc(self):
        # pares singular/plural que aparecem no dataset e precisam dar o mesmo token
        pares = [
            ("cartaz", "cartazes"), ("voz", "vozes"), ("uso", "usos"), ("lei", "leis"), ("livre", "livres"),
            ("jornal", "jornais"), ("haicai", "haicais"), ("imagem", "imagens"), ("papel", "papeis"),
            ("escolar", "escolares"), ("mestre", "mestres"), ("item", "itens"), ("real", "reais"),
        ]
        for singular, plural in pares:
            with self.subTest(par=(singular, plural)):
                self.assertEqual(tokens(singular), tokens(plural))
                self.assertTrue(tokens(singular))

    def test_stopword_no_plural_tambem_sai(self):
        self.assertEqual(tokens("bimestres semanas turmas"), [])

    def test_consulta_no_singular_acha_texto_no_plural(self):
        indice = Indice([Habilidade("EF69LP90", frozenset({6}), "Criar haicais, cartazes e vozes de personagens.")])
        for consulta in ("haicai", "cartaz", "voz", "personagem"):
            with self.subTest(consulta=consulta):
                self.assertEqual(codigos(indice.candidatas(consulta, "6º ano")), ["EF69LP90"])


class AnoDaTurmaTest(unittest.TestCase):
    def test_ano_da_turma(self):
        self.assertEqual(ano_da_turma("6º ano"), 6)
        self.assertEqual(ano_da_turma("7º ano"), 7)
        for invalida in ("8º ano", "6º", ""):
            with self.subTest(turma=invalida):
                with self.assertRaises(ValueError):
                    ano_da_turma(invalida)


class CandidatasTest(unittest.TestCase):
    def setUp(self):
        self.indice = Indice(H)

    def test_ranqueia_por_relevancia(self):
        r = codigos(self.indice.candidatas("notícia sobre a escola", "6º ano"))
        self.assertEqual(set(r[:2]), {"EF06LP02", "EF67LP09"})
        self.assertNotIn("EF69LP53", r)

    def test_filtra_por_ano(self):
        with self.assertRaises(SemCandidatas):
            self.indice.candidatas("oração sujeito predicado", "6º ano")
        self.assertEqual(codigos(self.indice.candidatas("oração sujeito predicado", "7º ano")), ["EF07LP07"])

    def test_habilidade_de_varios_anos(self):
        for turma in ("6º ano", "7º ano"):
            with self.subTest(turma=turma):
                self.assertIn("EF69LP53", codigos(self.indice.candidatas("contos e poemas", turma)))

    def test_ignora_maiusculas_e_acentos(self):
        a = codigos(self.indice.candidatas("NOTICIA", "6º ano"))
        b = codigos(self.indice.candidatas("notícia", "6º ano"))
        self.assertEqual(a, b)
        self.assertTrue(a)

    def test_empate_ordena_por_codigo(self):
        iguais = [
            Habilidade("EF06LP91", frozenset({6}), "Texto igual para empate."),
            Habilidade("EF06LP90", frozenset({6}), "Texto igual para empate."),
        ]
        self.assertEqual(codigos(Indice(iguais).candidatas("empate", "6º ano")), ["EF06LP90", "EF06LP91"])

    def test_k_limita_o_resultado(self):
        self.assertEqual(len(self.indice.candidatas("notícia", "6º ano", k=1)), 1)

    def test_so_pontuacao_positiva(self):
        r = self.indice.candidatas("notícia", "6º ano")
        self.assertLess(len(r), 3)  # EF69LP53 também é do 6º ano, mas não tem a palavra
        self.assertTrue(all(c.score > 0 for c in r))

    def test_texto_vazio_ou_so_stopwords(self):
        for texto in ("", "a de o"):
            with self.subTest(texto=texto):
                with self.assertRaises(SemCandidatas):
                    self.indice.candidatas(texto, "6º ano")

    def test_descricao_oficial_intacta(self):
        c = self.indice.candidatas("notícia impressa", "7º ano")[0]
        self.assertEqual(c.descricao_oficial, "Planejar notícia impressa e para circulação em outras mídias.")
        self.assertGreater(c.score, 0)

    def test_turma_invalida(self):
        with self.assertRaises(ValueError):
            self.indice.candidatas("notícia", "8º ano")


class DesdeDbTest(unittest.TestCase):
    def test_caminho_com_caracteres_especiais_nao_cria_arquivo_extra(self):
        with tempfile.TemporaryDirectory() as raiz:
            pasta = "a#b?c%41 d"
            src = Path(raiz) / "ef.json"
            src.write_text(json.dumps(FIXTURE), encoding="utf-8")
            db = Path(raiz) / pasta / "bncc.sqlite"
            build_db(src, db)
            antes = sorted(os.listdir(raiz))
            r = Indice.desde_db(db).candidatas("campo jornalístico", "6º ano")
            self.assertIn("EF06LP01", codigos(r))
            self.assertEqual(sorted(os.listdir(raiz)), antes)

    def test_desde_db_e_contexto_entra_na_busca(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "ef.json"
            src.write_text(json.dumps(FIXTURE), encoding="utf-8")
            db = Path(d) / "bncc.sqlite"
            build_db(src, db)
            r = Indice.desde_db(db).candidatas("campo jornalístico", "6º ano")
            self.assertIn("EF06LP01", codigos(r))


if __name__ == "__main__":
    unittest.main()
