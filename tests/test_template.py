import json
import unittest

from plano.template import (
    TEMPLATES_DIR,
    alvo_por_campo,
    aparar_campos,
    clean_codes,
    cortar_no_limite,
    field_lengths,
    load_template,
    request_schema,
)

TEXTOS = {
    "especificacoes",
    "metodologia",
    "atividades_avaliacoes",
    "recursos_didaticos",
    "referencias",
    "registro_adaptacao",
}


class TemplateTest(unittest.TestCase):
    def setUp(self):
        self.t = load_template(TEMPLATES_DIR / "plano-unidade-neopolis.schema.json")

    def test_request_schema_injeta_enum(self):
        r = request_schema(self.t, ["EF06LP01", "EF67LP03"])
        self.assertEqual(r["properties"]["habilidades"]["items"]["enum"], ["EF06LP01", "EF67LP03"])

    def test_request_schema_remove_metadados(self):
        r = request_schema(self.t, ["EF06LP01"])
        self.assertNotIn("x-template", r)
        self.assertNotIn('"x-', json.dumps(r))

    def test_request_schema_nao_muta_original(self):
        request_schema(self.t, ["A"])
        request_schema(self.t, ["B", "C"])
        self.assertEqual(self.t["properties"]["habilidades"]["items"]["enum"], [])
        self.assertIn("x-template", self.t)

    def test_request_schema_sem_candidatas(self):
        with self.assertRaises(ValueError):
            request_schema(self.t, [])

    def test_request_schema_deduplica_candidatas(self):
        r = request_schema(self.t, ["A", "A", "B"])
        self.assertEqual(r["properties"]["habilidades"]["items"]["enum"], ["A", "B"])

    def test_clean_codes_dedup_ordem(self):
        self.assertEqual(clean_codes(["B", "A", "B"], ["A", "B"]), ["B", "A"])

    def test_clean_codes_fora_das_candidatas(self):
        self.assertEqual(clean_codes(["X", "A"], ["A"]), ["A"])

    def test_field_lengths_caracteres(self):
        r = field_lengths({"metodologia": "ação 📚"}, self.t)
        self.assertEqual(r["metodologia"], 6)
        self.assertEqual(r["referencias"], 0)
        self.assertNotIn("habilidades", r)

    def test_field_lengths_todos_campos_texto(self):
        self.assertEqual(set(field_lengths({}, self.t)), TEXTOS)


class AlvoPorCampoTest(unittest.TestCase):
    def test_alvo_por_campo_inteiro(self):
        t = load_template(TEMPLATES_DIR / "plano-unidade-neopolis.schema.json")
        self.assertEqual(alvo_por_campo(t), {campo: 230 for campo in TEXTOS})

    def test_alvo_por_campo_dict(self):
        t = {
            "x-template": {"alvo_caracteres": {"a": 5, "b": 7}},
            "properties": {"habilidades": {"type": "array"}, "a": {"type": "string"}, "b": {"type": "string"}},
        }
        self.assertEqual(alvo_por_campo(t), {"a": 5, "b": 7})

    def test_alvo_por_campo_dict_incompleto(self):
        t = {
            "x-template": {"alvo_caracteres": {"a": 5}},
            "properties": {"a": {"type": "string"}, "b": {"type": "string"}},
        }
        with self.assertRaises(ValueError):
            alvo_por_campo(t)


class CortarNoLimiteTest(unittest.TestCase):
    def test_dentro_do_limite_nao_muda(self):
        self.assertEqual(cortar_no_limite("Leitura de texto", 60), "Leitura de texto")

    def test_corta_na_ultima_frase_inteira(self):
        texto = "Leitura de notícia sobre a escola. Produção de notícia para o jornal mural"
        r = cortar_no_limite(texto, 60)
        self.assertEqual(r, "Leitura de notícia sobre a escola.")

    def test_sem_frase_corta_na_ultima_palavra_inteira(self):
        texto = "Apresentação de trabalho encerrando projeto literário da turma inteira"
        r = cortar_no_limite(texto, 60)
        self.assertEqual(r, "Apresentação de trabalho encerrando projeto literário")

    def test_nao_deixa_conectivo_pendurado(self):
        r = cortar_no_limite("Leitura de notícia sobre a escola e produção de notícia para a turma", 50)
        self.assertFalse(r.endswith((" e", " para", " de", " a")))
        self.assertLessEqual(len(r), 50)

    def test_limite_cai_exatamente_no_fim_de_uma_palavra(self):
        self.assertEqual(cortar_no_limite("aaaa bbbb cccc", 9), "aaaa bbbb")

    def test_palavra_unica_maior_que_o_limite_corta_seco(self):
        self.assertEqual(cortar_no_limite("á" * 70, 60), "á" * 60)

    def test_nunca_devolve_vazio(self):
        self.assertTrue(cortar_no_limite("de " + "x" * 70, 10))

    def test_sem_pontuacao_solta_no_fim(self):
        self.assertEqual(cortar_no_limite("Leitura de texto, produção de texto; revisão final", 30), "Leitura de texto, produção")


class AplicarLimiteRigidoTest(unittest.TestCase):
    def setUp(self):
        self.t = load_template(TEMPLATES_DIR / "plano-semanal-penedo.schema.json")

    def test_apara_so_o_que_passou_do_limite(self):
        out = {"habilidades": ["EF06LP01"], "desdobramentos": "d" * 80, "resultado_avaliacao": "Entrega de trabalhos"}
        novo, aparados = aparar_campos(out, self.t)
        self.assertEqual(aparados, ["desdobramentos"])
        self.assertLessEqual(len(novo["desdobramentos"]), 60)
        self.assertEqual(novo["resultado_avaliacao"], "Entrega de trabalhos")
        self.assertEqual(out["desdobramentos"], "d" * 80)  # original intacto

    def test_unidade_nao_tem_limite_rigido(self):
        t = load_template(TEMPLATES_DIR / "plano-unidade-neopolis.schema.json")
        out = {"metodologia": "m" * 290}
        novo, aparados = aparar_campos(out, t)
        self.assertEqual(aparados, [])
        self.assertEqual(novo, out)


if __name__ == "__main__":
    unittest.main()
