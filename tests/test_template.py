import json
import unittest

from plano.template import (
    TEMPLATES_DIR,
    alvo_por_campo,
    clean_codes,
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


if __name__ == "__main__":
    unittest.main()
