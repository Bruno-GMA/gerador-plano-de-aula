"""Merge do CSV do llama-bench com metadados da execução e RSS de pico."""

import csv
import io
import os
import re
import tempfile
from pathlib import Path

RUN_COLUMNS = (
    "run_id",
    "timestamp_utc",
    "model_id",
    "family",
    "quant",
    "status",
    "peak_rss_mb",
    "llamacpp_commit",
    "os",
    "cpu_model",
    "cpu_features",
    "loadavg_1m",
)

_RSS_RE = re.compile(r"Maximum resident set size \(kbytes\):\s*(\d+)")


def parse_peak_rss_mb(time_v_text: str) -> float | None:
    """Extrai o RSS de pico (MB) da saída de `/usr/bin/time -v`."""
    m = _RSS_RE.search(time_v_text)
    if not m:
        return None
    return round(int(m.group(1)) / 1024, 1)


def annotate_rows(bench_csv_text: str, extra: dict[str, str]) -> list[dict[str, str]]:
    """Linhas do CSV do llama-bench + colunas de `extra`.

    Colunas do llama-bench têm precedência: em conflito, a chave de `extra`
    ganha o prefixo `run_`.
    """
    reader = csv.DictReader(io.StringIO(bench_csv_text))
    fields = reader.fieldnames or []
    renamed = {}
    for key, value in extra.items():
        new_key = f"run_{key}" if key in fields else key
        renamed[new_key] = value
    return [{**row, **renamed} for row in reader]


def append_results(rows: list[dict], path: Path) -> None:
    """Anexa linhas ao CSV, criando-o ou unindo colunas se necessário."""
    if not rows:
        return
    path = Path(path)
    existing: list[dict] = []
    columns: list[str] = []
    if path.exists() and path.stat().st_size > 0:
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            columns = list(reader.fieldnames or [])
            existing = list(reader)

    new_columns = list(columns)
    for row in rows:
        for key in row:
            if key not in new_columns:
                new_columns.append(key)

    if columns and new_columns == columns:
        with open(path, "a", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=columns, restval="").writerows(rows)
        return

    # Reescrita atômica: temp no mesmo diretório + os.replace.
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        os.chmod(tmp_name, 0o644)
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=new_columns, restval="")
            writer.writeheader()
            writer.writerows(existing)
            writer.writerows(rows)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except FileNotFoundError:
            pass
        raise
