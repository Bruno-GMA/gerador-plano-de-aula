import json
import unittest
from pathlib import Path

SCHEMA = Path(__file__).resolve().parent.parent / "schemas" / "plano-unidade-neopolis.schema.json"
ORDEM = [
    "habilidades",
    "especificacoes",
    "metodologia",
    "atividades_avaliacoes",
    "recursos_didaticos",
    "referencias",
    "registro_adaptacao",
]
TEXTOS = ORDEM[1:]


class SchemaPlanoUnidadeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = json.loads(SCHEMA.read_text(encoding="utf-8"))

    def test_ordem_dos_campos(self):
        self.assertEqual(list(self.s["properties"]), ORDEM)
        self.assertEqual(self.s["required"], ORDEM)

    def test_habilidades_restritas(self):
        h = self.s["properties"]["habilidades"]
        self.assertEqual(h["type"], "array")
        self.assertEqual(h["items"], {"type": "string", "enum": []})
        self.assertEqual(h["minItems"], 1)
        self.assertEqual(h["maxItems"], 3)

    def test_textos_com_teto(self):
        for campo in TEXTOS:
            with self.subTest(campo=campo):
                self.assertEqual(
                    self.s["properties"][campo],
                    {"type": "string", "minLength": 1, "maxLength": 300},
                )

    def test_sem_campos_extras(self):
        self.assertIs(self.s["additionalProperties"], False)
        self.assertEqual(self.s["type"], "object")

    def test_metadados(self):
        t = self.s["x-template"]
        self.assertEqual(t["id"], "plano-unidade-neopolis/v1")
        self.assertEqual(t["tipo"], "Unidade")
        self.assertEqual(t["componente"], "Língua Portuguesa")
        self.assertEqual(t["turmas"], ["6º ano", "7º ano"])
        self.assertEqual(t["etapas"], ["1º bimestre", "2º bimestre", "3º bimestre", "4º bimestre"])
        self.assertEqual(t["alvo_caracteres"], 230)
        self.assertEqual(set(t["rotulos"]), set(ORDEM))
        self.assertEqual(t["rotulos"]["atividades_avaliacoes"], "Atividades/Avaliações")


if __name__ == "__main__":
    unittest.main()
