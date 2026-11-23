import csv
import fcntl
import http.client
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from bench import run
from bench.download import ChecksumError

HERE = Path(__file__).resolve().parent
FAKE = HERE / "fake_llama_bench.py"
FAKE_TIME = HERE / "fake_time.py"
SHA = "0" * 64


def make_env(swap=False):
    return {
        "timestamp_utc": "2026-01-01T00:00:00Z",
        "os_release": {"PRETTY_NAME": "Ubuntu Test"},
        "lscpu": {"model_name": "Neoverse-N1"},
        "cpu_features": {"asimd": True, "asimddp": True, "i8mm": False, "sve": False},
        "loadavg": [0.5, 0.4, 0.3],
        "swap_active": swap,
        "llamacpp": {"commit": "abc1234"},
    }


def grid_toml(ids):
    out = "[bench]\npp = 512\ntg = 128\nrepetitions = 2\nthreads = [1, 2]\n"
    for i in ids:
        out += (
            f'\n[[models]]\nid = "{i}"\nfamily = "F"\nquant = "Q4_K_M"\n'
            f'hf_repo = "o/r"\nhf_file = "{i}.gguf"\nsha256 = "{SHA}"\n'
        )
    return out


class RunTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.models = self.tmp / "models"
        self.models.mkdir()
        self.out = self.tmp / "results"
        self.lock = self.tmp / "bench.lock"
        self.env = make_env()
        for p in (
            mock.patch.object(run, "time_prefix", lambda report: []),
            mock.patch.object(run, "collect_env", lambda path: self.env),
        ):
            p.start()
            self.addCleanup(p.stop)

    def argv(self, *extra):
        return [
            "--grid", str(self.tmp / "grid.toml"), "--models-dir", str(self.models),
            "--llama-bench", str(FAKE), "--build-info", str(self.tmp / "bi.json"),
            "--out-dir", str(self.out), "--lock-file", str(self.lock),
            *extra,
        ]

    def invoke(self, ids, *extra, create=True):
        (self.tmp / "grid.toml").write_text(grid_toml(ids))
        if create:
            for i in ids:
                (self.models / f"{i}.gguf").write_text("x")
        return run.main(self.argv("--skip-download", *extra))

    def bench_files(self):
        return list(self.out.glob("bench-*.csv")) if self.out.exists() else []

    def rows(self):
        files = self.bench_files()
        self.assertEqual(len(files), 1)
        with open(files[0], newline="") as f:
            return list(csv.DictReader(f))

    def test_happy_path(self):
        self.assertEqual(self.invoke(["ok1", "ok2"]), 0)
        rows = self.rows()
        self.assertEqual(len(rows), 8)
        self.assertTrue(all(r["status"] == "ok" for r in rows))
        self.assertEqual(rows[0]["llamacpp_commit"], "abc1234")
        self.assertEqual(rows[0]["os"], "Ubuntu Test")
        self.assertEqual(rows[0]["cpu_model"], "Neoverse-N1")
        self.assertEqual(rows[0]["cpu_features"], "asimd,asimddp")
        self.assertEqual(rows[0]["peak_rss_mb"], "")
        envs = list(self.out.glob("env-*.json"))
        self.assertEqual(len(envs), 1)
        self.assertEqual(json.loads(envs[0].read_text())["llamacpp"]["commit"], "abc1234")

    def test_peak_rss_from_time_report(self):
        with mock.patch.object(run, "time_prefix", lambda r: [str(FAKE_TIME), "-v", "-o", str(r)]):
            self.assertEqual(self.invoke(["ok1"]), 0)
        rows = self.rows()
        self.assertEqual({r["peak_rss_mb"] for r in rows}, {"2560.0"})

    def test_error_tail_excludes_time_report(self):
        with mock.patch.object(run, "time_prefix", lambda r: [str(FAKE_TIME), "-v", "-o", str(r)]):
            self.assertEqual(self.invoke(["boom"]), 1)
        tail = self.rows()[0]["error_tail"]
        self.assertIn("erro simulado", tail)
        self.assertNotIn("Maximum resident", tail)

    def test_aborts_when_swap_active(self):
        self.env = make_env(swap=True)
        self.assertEqual(self.invoke(["ok1"]), 2)
        self.assertEqual(self.bench_files(), [])

    def test_aborts_when_swap_unknown(self):
        self.env = make_env(swap=None)
        self.assertEqual(self.invoke(["ok1"]), 2)
        self.assertEqual(self.bench_files(), [])

    def test_allow_swap_flag(self):
        self.env = make_env(swap=True)
        self.assertEqual(self.invoke(["ok1"], "--allow-swap"), 0)

    def test_failure_keeps_other_results(self):
        self.assertEqual(self.invoke(["ok1", "boom", "ok2"]), 1)
        rows = self.rows()
        self.assertEqual(sum(r["status"] == "ok" for r in rows), 8)
        errs = [r for r in rows if r["status"] == "error"]
        self.assertEqual(len(errs), 1)
        self.assertEqual(errs[0]["model_id"], "boom")
        self.assertTrue(errs[0]["error_tail"].strip())

    def test_missing_model_file_is_error(self):
        (self.tmp / "grid.toml").write_text(grid_toml(["ok1", "gone"]))
        (self.models / "ok1.gguf").write_text("x")
        self.assertEqual(run.main(self.argv("--skip-download")), 1)
        errs = [r for r in self.rows() if r["status"] == "error"]
        self.assertEqual(len(errs), 1)
        self.assertIn("gone.gguf", errs[0]["error_tail"])

    def test_lock_busy(self):
        with open(self.lock, "w") as f:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assertEqual(self.invoke(["ok1"]), 3)
        self.assertEqual(list(self.out.glob("*")) if self.out.exists() else [], [])

    def test_only_filter(self):
        self.assertEqual(self.invoke(["ok1", "ok2"], "--only", "ok2"), 0)
        rows = self.rows()
        self.assertEqual(len(rows), 4)
        self.assertEqual({r["model_id"] for r in rows}, {"ok2"})

    def test_download_path_called_without_skip_flag(self):
        (self.tmp / "grid.toml").write_text(grid_toml(["ok1", "ok2"]))

        def fake_ensure(spec, models_dir):
            p = Path(models_dir) / spec.hf_file
            p.write_text("x")
            return p

        with mock.patch.object(run, "ensure_model", side_effect=fake_ensure) as m:
            self.assertEqual(run.main(self.argv()), 0)
        self.assertEqual([c.args[0].id for c in m.call_args_list], ["ok1", "ok2"])
        self.assertEqual(m.call_args_list[0].args[1], self.models)
        self.assertEqual(len(self.rows()), 8)

    def test_skip_download_does_not_call_ensure_model(self):
        with mock.patch.object(run, "ensure_model") as m:
            self.assertEqual(self.invoke(["ok1"]), 0)
        m.assert_not_called()

    def test_checksum_error_becomes_error_row_and_continues(self):
        (self.tmp / "grid.toml").write_text(grid_toml(["bad", "ok2"]))

        def fake_ensure(spec, models_dir):
            if spec.id == "bad":
                raise ChecksumError("sha256 incorreto para bad.gguf")
            p = Path(models_dir) / spec.hf_file
            p.write_text("x")
            return p

        with mock.patch.object(run, "ensure_model", side_effect=fake_ensure):
            self.assertEqual(run.main(self.argv()), 1)
        rows = self.rows()
        errs = [r for r in rows if r["status"] == "error"]
        self.assertEqual(len(errs), 1)
        self.assertEqual(errs[0]["model_id"], "bad")
        self.assertIn("sha256 incorreto", errs[0]["error_tail"])
        self.assertEqual(sum(r["status"] == "ok" for r in rows), 4)

    def test_network_error_becomes_error_row(self):
        (self.tmp / "grid.toml").write_text(grid_toml(["net"]))
        with mock.patch.object(run, "ensure_model", side_effect=OSError("sem rede")):
            self.assertEqual(run.main(self.argv()), 1)
        self.assertIn("sem rede", self.rows()[0]["error_tail"])

    def test_incomplete_read_becomes_error_row_and_continues(self):
        (self.tmp / "grid.toml").write_text(grid_toml(["cut", "ok2"]))

        def fake_ensure(spec, models_dir):
            if spec.id == "cut":
                raise http.client.IncompleteRead(b"")
            p = Path(models_dir) / spec.hf_file
            p.write_text("x")
            return p

        with mock.patch.object(run, "ensure_model", side_effect=fake_ensure):
            self.assertEqual(run.main(self.argv()), 1)
        rows = self.rows()
        errs = [r for r in rows if r["status"] == "error"]
        self.assertEqual(len(errs), 1)
        self.assertEqual(errs[0]["model_id"], "cut")
        self.assertIn("IncompleteRead", errs[0]["error_tail"])
        self.assertEqual(sum(r["status"] == "ok" for r in rows), 4)

    def test_zero_csv_rows_is_error(self):
        self.assertEqual(self.invoke(["empty1", "ok2"]), 1)
        rows = self.rows()
        errs = [r for r in rows if r["status"] == "error"]
        self.assertEqual(len(errs), 1)
        self.assertEqual(errs[0]["model_id"], "empty1")
        self.assertIn("sem linhas CSV", errs[0]["error_tail"])
        self.assertEqual(sum(r["status"] == "ok" for r in rows), 4)

    def test_unopenable_lock_file_exits_2(self):
        self.lock = self.tmp / "no-such-dir" / "bench.lock"
        self.assertEqual(self.invoke(["ok1"]), 2)
        self.assertEqual(self.bench_files(), [])


if __name__ == "__main__":
    unittest.main()
