import tempfile
import unittest
from pathlib import Path

from bench.grid import BenchParams, GridError, build_command, load_grid

FIXTURE = Path(__file__).parent / "fixtures" / "grid_ok.toml"
SHA = "0" * 64


def model_block(id="m1", quant="Q4_K_M", sha=SHA):
    return (
        "[[models]]\n"
        f'id = "{id}"\nfamily = "F"\nquant = "{quant}"\n'
        'hf_repo = "org/repo"\nhf_file = "f.gguf"\n'
        f'sha256 = "{sha}"\n'
    )


def bench_block(threads="[1, 2]"):
    return f"[bench]\npp = 512\ntg = 128\nrepetitions = 5\nthreads = {threads}\n"


class LoadGridTest(unittest.TestCase):
    def load_text(self, text):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "grid.toml"
            p.write_text(text, encoding="utf-8")
            return load_grid(p)

    def test_load_grid_ok(self):
        grid = load_grid(FIXTURE)
        self.assertEqual(grid.params, BenchParams(512, 128, 5, (1, 2)))
        self.assertEqual(len(grid.models), 1)
        self.assertEqual(grid.models[0].quant, "Q4_K_M")

    def test_rejects_unknown_quant(self):
        with self.assertRaises(GridError) as cm:
            self.load_text(bench_block() + model_block(quant="Q3_K_S"))
        self.assertIn("Q3_K_S", str(cm.exception))

    def test_rejects_duplicate_ids(self):
        with self.assertRaises(GridError):
            self.load_text(bench_block() + model_block("a") + model_block("a"))

    def test_rejects_bad_sha256(self):
        with self.assertRaises(GridError):
            self.load_text(bench_block() + model_block(sha="abc"))

    def test_rejects_bad_threads(self):
        for threads in ("[]", "[0]"):
            with self.subTest(threads=threads):
                with self.assertRaises(GridError):
                    self.load_text(bench_block(threads) + model_block())


class BuildCommandTest(unittest.TestCase):
    def test_build_command(self):
        cmd = build_command(Path("/opt/lb"), Path("/m/x.gguf"), BenchParams(512, 128, 5, (1, 2)))
        self.assertEqual(
            cmd,
            ["/opt/lb", "-m", "/m/x.gguf", "-p", "512", "-n", "128", "-r", "5", "-t", "1,2", "-o", "csv"],
        )


if __name__ == "__main__":
    unittest.main()
