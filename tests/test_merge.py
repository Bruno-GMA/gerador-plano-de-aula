import csv
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from bench.merge import RUN_COLUMNS, annotate_rows, append_results, parse_peak_rss_mb

FIX = Path(__file__).parent / "fixtures"
# Fixture numbers are invented test data, not real measurements.
BENCH = (FIX / "llama_bench.csv").read_text(encoding="utf-8")


def with_column(text, name, value):
    lines = text.strip().splitlines()
    return "\n".join([lines[0] + "," + name] + [l + "," + value for l in lines[1:]]) + "\n"


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


class MergeTest(unittest.TestCase):
    def test_peak_rss(self):
        text = (FIX / "time_v.txt").read_text(encoding="utf-8")
        self.assertEqual(parse_peak_rss_mb(text), 2560.0)
        self.assertIsNone(parse_peak_rss_mb(""))

    def test_annotate_preserves_unknown_columns(self):
        rows = annotate_rows(with_column(BENCH, "foo_novo", "x"), {"model_id": "m1"})
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r["foo_novo"] == "x" for r in rows))

    def test_annotate_adds_extra(self):
        rows = annotate_rows(BENCH, {"model_id": "m1"})
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r["model_id"] == "m1" for r in rows))

    def test_annotate_conflict_prefix(self):
        rows = annotate_rows(with_column(BENCH, "model_id", "orig"), {"model_id": "m1"})
        for r in rows:
            self.assertEqual(r["model_id"], "orig")
            self.assertEqual(r["run_model_id"], "m1")

    def test_annotate_empty(self):
        self.assertEqual(annotate_rows("", {"a": "b"}), [])
        self.assertEqual(annotate_rows("a,b\n", {"a": "b"}), [])

    def test_run_columns(self):
        self.assertIn("peak_rss_mb", RUN_COLUMNS)

    def test_append_creates_then_appends(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "out.csv"
            rows = annotate_rows(BENCH, {"model_id": "m1"})
            append_results(rows, p)
            append_results(rows, p)
            self.assertEqual(p.read_text(encoding="utf-8").count("build_commit"), 1)
            self.assertEqual(len(read(p)), 8)

    def test_append_unions_columns(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "out.csv"
            append_results(annotate_rows(BENCH, {"model_id": "m1"}), p)
            append_results([{"model_id": "m2", "error_tail": "boom"}], p)
            out = read(p)
            self.assertEqual(len(out), 5)
            self.assertIn("error_tail", out[0])
            self.assertTrue(all(r["error_tail"] == "" for r in out[:4]))
            self.assertEqual(out[4]["error_tail"], "boom")
            self.assertEqual(out[4]["avg_ts"], "")
            self.assertEqual(out[0]["build_commit"], "abc1234")

    def test_union_rewrite_is_atomic_on_failure(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "out.csv"
            append_results(annotate_rows(BENCH, {"model_id": "m1"}), p)
            before = p.read_bytes()
            with mock.patch.object(
                csv.DictWriter, "writerows", side_effect=OSError("disk full")
            ):
                with self.assertRaises(OSError):
                    append_results([{"model_id": "m2", "error_tail": "x"}], p)
            self.assertEqual(p.read_bytes(), before)
            self.assertEqual([x.name for x in Path(d).iterdir()], ["out.csv"])

    def test_append_empty_noop(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "out.csv"
            append_results([], p)
            self.assertFalse(p.exists())


if __name__ == "__main__":
    unittest.main()
