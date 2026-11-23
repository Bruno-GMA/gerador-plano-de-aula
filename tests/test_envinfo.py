import unittest
from pathlib import Path

from bench.envinfo import cpu_features, parse_lscpu, swap_active

FIX = Path(__file__).parent / "fixtures"


class EnvInfoTest(unittest.TestCase):
    def test_parse_lscpu(self):
        info = parse_lscpu((FIX / "lscpu_n1.txt").read_text())
        self.assertEqual(info["architecture"], "aarch64")
        self.assertEqual(info["cpus"], 2)
        self.assertEqual(info["model_name"], "Neoverse-N1")
        self.assertIn("asimddp", info["flags"])

    def test_parse_lscpu_without_flags_line(self):
        info = parse_lscpu("Architecture: aarch64\nCPU(s): 2\n")
        self.assertEqual(info["flags"], [])

    def test_cpu_features_n1(self):
        flags = parse_lscpu((FIX / "lscpu_n1.txt").read_text())["flags"]
        self.assertEqual(
            cpu_features(flags),
            {"asimd": True, "asimddp": True, "i8mm": False, "sve": False},
        )

    def test_swap_active_on_off(self):
        self.assertTrue(swap_active((FIX / "proc_swaps_on.txt").read_text()))
        self.assertFalse(swap_active((FIX / "proc_swaps_off.txt").read_text()))
        self.assertFalse(swap_active(""))


if __name__ == "__main__":
    unittest.main()
