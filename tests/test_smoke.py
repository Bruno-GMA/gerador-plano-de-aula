import json
import unittest

from plano.smoke import avisos, build_messages, check_output, resolve_entradas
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


def saida_semanal(habilidades, desdobramentos="Leitura de texto", resultado="Entrega de trabalhos"):
    return json.dumps(
        {"habilidades": habilidades, "desdobramentos": desdobramentos, "resultado_avaliacao": resultado},
        ensure_ascii=False,
    )


class CheckOutputSemanalTest(unittest.TestCase):
    def setUp(self):
        self.t = load_template(TEMPLATES_DIR / "plano-semanal-penedo.schema.json")

    def test_semanal_no_limite(self):
        r = check_output(saida_semanal(["EF06LP01"], "d" * 60), self.t, list(CANDIDATAS))
        self.assertTrue(r["ok"])
        self.assertEqual(r["no_teto"], ["desdobramentos"])

    def test_semanal_abaixo_do_limite_nao_sinaliza(self):
        r = check_output(saida_semanal(["EF06LP01"]), self.t, list(CANDIDATAS))
        self.assertTrue(r["ok"])
        self.assertEqual(r["no_teto"], [])

    def test_semanal_desdobramentos_acima_do_limite(self):
        r = check_output(saida_semanal(["EF06LP01"], "d" * 61), self.t, list(CANDIDATAS))
        self.assertFalse(r["ok"])

    def test_semanal_resultado_acima_do_limite(self):
        r = check_output(saida_semanal(["EF06LP01"], resultado="r" * 91), self.t, list(CANDIDATAS))
        self.assertFalse(r["ok"])

    def test_semanal_acentos_contam_caracteres(self):
        r = check_output(saida_semanal(["EF06LP01"], "á" * 60), self.t, list(CANDIDATAS))
        self.assertTrue(r["ok"])
        self.assertEqual(r["lengths"]["desdobramentos"], 60)


class AvisosTest(unittest.TestCase):
    def test_avisa_possivel_corte(self):
        r = {"ok": True, "no_teto": ["desdobramentos", "resultado_avaliacao"]}
        self.assertEqual(
            avisos(r),
            [
                "aviso: possível corte em desdobramentos (tamanho igual ao máximo)",
                "aviso: possível corte em resultado_avaliacao (tamanho igual ao máximo)",
            ],
        )

    def test_sem_aviso_quando_nada_no_teto(self):
        self.assertEqual(avisos({"ok": True, "no_teto": []}), [])

    def test_sem_aviso_quando_saida_invalida(self):
        self.assertEqual(avisos({"ok": False, "erro": "JSON inválido"}), [])


class ResolveEntradasTest(unittest.TestCase):
    def setUp(self):
        self.semanal = load_template(TEMPLATES_DIR / "plano-semanal-penedo.schema.json")

    def test_resolve_entradas_falta_periodo(self):
        with self.assertRaises(ValueError) as cm:
            resolve_entradas(self.semanal, {"turma": "6º ano", "periodo": None})
        self.assertIn("periodo", str(cm.exception))

    def test_resolve_entradas_ignora_extras(self):
        r = resolve_entradas(
            self.semanal, {"turma": "6º ano", "etapa": "1º bimestre", "periodo": "30/11 a 04/12"}
        )
        self.assertEqual(r, {"turma": "6º ano", "periodo": "30/11 a 04/12"})
        self.assertEqual(list(r), ["turma", "periodo"])


class BuildMessagesTest(unittest.TestCase):
    def tudo(self, nome, entradas, texto):
        t = load_template(TEMPLATES_DIR / nome)
        msgs = build_messages(t, CANDIDATAS, texto, entradas)
        self.assertEqual([m["role"] for m in msgs], ["system", "user"])
        return "\n".join(m["content"] for m in msgs)

    def test_unidade_prompt(self):
        tudo = self.tudo(
            "plano-unidade-neopolis.schema.json",
            {"turma": "6º ano", "etapa": "2º bimestre"},
            "Vou trabalhar notícia.",
        )
        for esperado in (
            "montar um plano de Unidade (um bimestre inteiro)",
            "- Metodologia (até 230 caracteres): como as aulas serão conduzidas",
            "Turma: 6º ano. Etapa: 2º bimestre.",
            "Como pensei o bimestre:",
            "Vou trabalhar notícia.",
            "EF67LP03: Desc dois.",
        ):
            self.assertIn(esperado, tudo)
        self.assertNotIn("Período", tudo)

    def test_semanal_prompt(self):
        tudo = self.tudo(
            "plano-semanal-penedo.schema.json",
            {"turma": "6º ano", "periodo": "30/11 a 04/12"},
            "Revisão do texto.",
        )
        for esperado in (
            "montar um plano semanal",
            "- Desdobramentos didático-pedagógicos (DesDP) (até 60 caracteres): as atividades feitas em sala",
            "(até 90 caracteres)",
            "Turma: 6º ano. Período: 30/11 a 04/12.",
            "Como pensei a semana:",
            "- Habilidades (escolha de 1 a 3 da lista):",
        ):
            self.assertIn(esperado, tudo)
        self.assertNotIn("bimestre", tudo)
        self.assertNotIn("Etapa", tudo)


if __name__ == "__main__":
    unittest.main()
