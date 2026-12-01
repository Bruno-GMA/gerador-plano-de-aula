import json
import unittest
from pathlib import Path

SCHEMA = Path(__file__).resolve().parent.parent / "schemas" / "plano-semanal-penedo.schema.json"
ORDEM = ["habilidades", "desdobramentos", "resultado_avaliacao"]


class SchemaPlanoSemanalTest(unittest.TestCase):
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

    def test_textos_com_teto_da_professora(self):
        p = self.s["properties"]
        # teto da gramática = 1,5 x o limite da professora (60 e 90); o código corta até o limite
        self.assertEqual(p["desdobramentos"], {"type": "string", "minLength": 1, "maxLength": 90})
        self.assertEqual(p["resultado_avaliacao"], {"type": "string", "minLength": 1, "maxLength": 135})

    def test_sem_campos_extras(self):
        self.assertIs(self.s["additionalProperties"], False)
        self.assertEqual(self.s["type"], "object")

    def test_sem_campo_de_status(self):
        self.assertFalse([n for n in self.s["properties"] if "status" in n])

    def test_metadados(self):
        t = self.s["x-template"]
        self.assertEqual(t["id"], "plano-semanal-penedo/v1")
        self.assertEqual(t["tipo"], "Semanal")
        self.assertEqual(t["componente"], "Língua Portuguesa")
        self.assertEqual(t["turmas"], ["6º ano", "7º ano"])
        self.assertEqual(t["entradas"], ["turma", "periodo"])
        self.assertNotIn("etapas", t)
        self.assertEqual(t["alvo_caracteres"], {"desdobramentos": 60, "resultado_avaliacao": 90})
        self.assertEqual(t["limite_rigido"], {"desdobramentos": 60, "resultado_avaliacao": 90})
        self.assertEqual(
            t["rotulos"],
            {
                "habilidades": "Habilidades",
                "desdobramentos": "Desdobramentos didático-pedagógicos (DesDP)",
                "resultado_avaliacao": "Resultado da avaliação",
            },
        )


if __name__ == "__main__":
    unittest.main()
