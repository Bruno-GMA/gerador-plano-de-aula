import hashlib
import tempfile
import unittest
from pathlib import Path

from bench.download import ChecksumError, ensure_model, hf_url
from bench.grid import ModelSpec

DATA = b"conteudo-de-teste" * 100
GOOD = hashlib.sha256(DATA).hexdigest()


def spec(sha=GOOD):
    return ModelSpec("m-q4_k_m", "M", "Q4_K_M", "org/repo-GGUF", "m-Q4_K_M.gguf", sha)


class DownloadTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.calls = []

    def fetch(self, url, dest):
        self.calls.append((url, dest))
        Path(dest).write_bytes(DATA)

    def test_hf_url(self):
        self.assertEqual(
            hf_url(spec()), "https://huggingface.co/org/repo-GGUF/resolve/main/m-Q4_K_M.gguf"
        )

    def test_downloads_and_verifies(self):
        p = ensure_model(spec(), self.dir, fetch=self.fetch)
        self.assertEqual(p, self.dir / "m-Q4_K_M.gguf")
        self.assertTrue(p.is_file())
        self.assertFalse((self.dir / "m-Q4_K_M.gguf.part").exists())
        self.assertEqual(len(self.calls), 1)

    def test_checksum_mismatch_removes_partial(self):
        with self.assertRaises(ChecksumError):
            ensure_model(spec("f" * 64), self.dir, fetch=self.fetch)
        self.assertFalse((self.dir / "m-Q4_K_M.gguf").exists())
        self.assertFalse((self.dir / "m-Q4_K_M.gguf.part").exists())

    def test_skips_existing_valid_file(self):
        (self.dir / "m-Q4_K_M.gguf").write_bytes(DATA)
        ensure_model(spec(), self.dir, fetch=self.fetch)
        self.assertEqual(self.calls, [])

    def test_redownloads_existing_corrupt_file(self):
        (self.dir / "m-Q4_K_M.gguf").write_bytes(b"corrompido")
        ensure_model(spec(), self.dir, fetch=self.fetch)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual((self.dir / "m-Q4_K_M.gguf").read_bytes(), DATA)

    def test_uppercase_sha_accepted(self):
        ensure_model(spec(GOOD.upper()), self.dir, fetch=self.fetch)
        self.assertEqual(len(self.calls), 1)


if __name__ == "__main__":
    unittest.main()
