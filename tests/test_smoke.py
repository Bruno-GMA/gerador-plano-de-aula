import json
import unittest

from plano.smoke import build_messages, check_output
from plano.template import TEMPLATES_DIR, load_template

CANDIDATAS = {"EF06LP01": "Desc um.", "EF67LP03": "Desc dois.", "EF69LP03": "Desc tres."}


def saida(habilidades, texto="Texto curto."):
    out = {k: texto for k in (
        "especificacoes", "metodologia", "atividades_avaliacoes",
        "recursos_didaticos", "referencias", "registro_adaptacao")}
    return json.dumps({"habilidades": habilidades, **out}, ensure_ascii=False)


class CheckOutputTest(unittest.TestCase):
    def setUp(self):
        self.t = load_template(TEMPLATES_DIR / "plano-unidade-neopolis.schema.json")

    def test_saida_valida(self):
        r = check_output(saida(["EF67LP03", "EF67LP03"]), self.t, list(CANDIDATAS))
        self.assertTrue(r["ok"])
        self.assertEqual(r["codes"], ["EF67LP03"])
        self.assertEqual(r["raw_codes"], ["EF67LP03", "EF67LP03"])
        self.assertEqual(r["lengths"]["metodologia"], len("Texto curto."))

    def test_json_invalido(self):
        r = check_output("{nao e json", self.t, list(CANDIDATAS))
        self.assertFalse(r["ok"])
        self.assertIn("json", r["erro"].lower())

    def test_codigo_fora_das_candidatas(self):
        r = check_output(saida(["EF99LP99"]), self.t, list(CANDIDATAS))
        self.assertFalse(r["ok"])

    def test_mais_de_tres_codigos(self):
        r = check_output(saida(list(CANDIDATAS) + ["EF06LP01"]), self.t, list(CANDIDATAS))
        self.assertFalse(r["ok"])

    def test_texto_acima_do_teto(self):
        r = check_output(saida(["EF06LP01"], "a" * 301), self.t, list(CANDIDATAS))
        self.assertFalse(r["ok"])


class BuildMessagesTest(unittest.TestCase):
    def test_prompt_tem_candidatas_alvo_e_texto(self):
        t = load_template(TEMPLATES_DIR / "plano-unidade-neopolis.schema.json")
        msgs = build_messages(t, CANDIDATAS, "Vou trabalhar notícia.", turma="6º ano", etapa="2º bimestre")
        tudo = "\n".join(m["content"] for m in msgs)
        self.assertEqual([m["role"] for m in msgs], ["system", "user"])
        self.assertIn("EF67LP03: Desc dois.", tudo)
        self.assertIn("230", tudo)
        self.assertIn("Vou trabalhar notícia.", tudo)
        self.assertIn("2º bimestre", tudo)


if __name__ == "__main__":
    unittest.main()
