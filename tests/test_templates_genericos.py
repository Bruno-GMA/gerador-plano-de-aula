import re
import unittest

from plano.template import ENTRADA_ROTULOS, TEMPLATES_DIR, alvo_por_campo, load_template

ARQUIVOS = sorted(TEMPLATES_DIR.glob("*.schema.json"))


class TodosOsModelosTest(unittest.TestCase):
    def cada_modelo(self):
        self.assertTrue(ARQUIVOS, "nenhum modelo em schemas/")
        for arq in ARQUIVOS:
            with self.subTest(arquivo=arq.name):
                yield arq, load_template(arq)

    def test_id_bate_com_arquivo(self):
        for arq, t in self.cada_modelo():
            stem = re.sub(r"\.schema\.json$", "", arq.name)
            self.assertEqual(t["x-template"]["id"], f"{stem}/v1")

    def test_habilidades_primeiro_e_required_na_ordem(self):
        for _, t in self.cada_modelo():
            self.assertEqual(list(t["properties"])[0], "habilidades")
            self.assertEqual(t["required"], list(t["properties"]))

    def test_rotulos_e_descricoes_cobrem_propriedades(self):
        for _, t in self.cada_modelo():
            meta = t["x-template"]
            props = set(t["properties"])
            self.assertEqual(set(meta["rotulos"]), props)
            self.assertEqual(set(meta["descricoes"]), props)

    def test_entradas_conhecidas(self):
        for _, t in self.cada_modelo():
            entradas = t["x-template"]["entradas"]
            self.assertTrue(entradas)
            self.assertLessEqual(set(entradas), set(ENTRADA_ROTULOS))

    def test_prompt_e_alvos_presentes(self):
        for _, t in self.cada_modelo():
            meta = t["x-template"]
            self.assertTrue(meta["prompt_plano"])
            self.assertTrue(meta["prompt_texto_livre"])
            self.assertTrue(alvo_por_campo(t))

    def test_alvos_e_limites_dentro_do_teto_da_gramatica(self):
        for _, t in self.cada_modelo():
            strings = {n: p for n, p in t["properties"].items() if p.get("type") == "string"}
            alvos = alvo_por_campo(t)
            self.assertEqual(set(alvos), set(strings))
            for n, alvo in alvos.items():
                self.assertLessEqual(alvo, strings[n]["maxLength"], n)
            limites = t["x-template"].get("limite_rigido", {})
            self.assertLessEqual(set(limites), set(strings))
            for n, limite in limites.items():
                self.assertGreaterEqual(limite, 1, n)
                self.assertLessEqual(limite, strings[n]["maxLength"], n)


if __name__ == "__main__":
    unittest.main()
