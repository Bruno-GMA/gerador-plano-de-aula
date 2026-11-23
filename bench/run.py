"""Runner do benchmark: roda llama-bench por modelo e grava CSV + env.

Códigos de saída: 0 tudo ok; 1 algum modelo falhou; 2 preflight abortou; 3 lock ocupado.
"""
import argparse
import fcntl
import http.client
import json
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from bench.download import ChecksumError, ensure_model
from bench.envinfo import collect_env
from bench.grid import GridError, build_command, load_grid
from bench.merge import RUN_COLUMNS, annotate_rows, append_results, parse_peak_rss_mb

TIME_CMD = ["/usr/bin/time", "-v"]
DEFAULT_LOCK = "/tmp/gerador-bench.lock"
ERROR_TAIL_LINES = 20


def time_prefix(report_path: Path) -> list[str]:
    """Prefixo do wrapper de tempo; o relatório vai para um arquivo próprio (-o),
    para não se misturar ao stderr do llama-bench."""
    return [*TIME_CMD, "-o", str(report_path)]


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def read_loadavg_1m() -> str:
    try:
        return str(float(Path("/proc/loadavg").read_text().split()[0]))
    except (OSError, ValueError, IndexError):
        return ""


def _parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="bench.run", description="Executa o benchmark llama-bench.")
    p.add_argument("--grid", type=Path, required=True)
    p.add_argument("--models-dir", type=Path, required=True)
    p.add_argument("--llama-bench", type=Path, required=True)
    p.add_argument("--build-info", type=Path, required=True)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--only", nargs="+", default=None, metavar="MODEL_ID")
    p.add_argument("--skip-download", action="store_true")
    p.add_argument("--allow-swap", action="store_true")
    p.add_argument("--lock-file", type=Path, default=Path(DEFAULT_LOCK))
    return p.parse_args(argv)


def _tail(text: str) -> str:
    return "\n".join(text.splitlines()[-ERROR_TAIL_LINES:])


def _base_meta(run_id: str, spec, env: dict, started: datetime) -> dict:
    os_release = env.get("os_release") or {}
    lscpu = env.get("lscpu") or {}
    features = env.get("cpu_features") or {}
    return {
        "run_id": run_id,
        "timestamp_utc": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "model_id": spec.id,
        "family": spec.family,
        "quant": spec.quant,
        "peak_rss_mb": "",
        "llamacpp_commit": (env.get("llamacpp") or {}).get("commit") or "",
        "os": os_release.get("PRETTY_NAME") or "",
        "cpu_model": lscpu.get("model_name") or "",
        "cpu_features": ",".join(name for name, on in features.items() if on),
        "loadavg_1m": read_loadavg_1m(),
    }


def _run_model(spec, args, grid, env, run_id) -> tuple[bool, list[dict]]:
    started = _utc_now()
    meta = _base_meta(run_id, spec, env, started)
    model_path = args.models_dir / spec.hf_file

    def error_row(tail: str) -> list[dict]:
        row = {c: "" for c in RUN_COLUMNS}
        row.update(meta)
        row["status"] = "error"
        row["error_tail"] = tail
        return [row]

    if not args.skip_download:
        try:
            ensure_model(spec, args.models_dir)
        except (ChecksumError, OSError, http.client.HTTPException) as e:  # URLError é OSError; IncompleteRead não
            return False, error_row(f"falha no download: {e}")
    if not model_path.is_file():
        return False, error_row(f"arquivo do modelo ausente: {model_path}")
    with tempfile.TemporaryDirectory(prefix="bench-time-") as tmpdir:
        report = Path(tmpdir) / "time.txt"
        cmd = [*time_prefix(report), *build_command(args.llama_bench, model_path, grid.params)]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True)
        except OSError as e:
            return False, error_row(f"falha ao executar {cmd[0]}: {e}")
        try:
            report_text = report.read_text()
        except OSError:
            report_text = ""
    if proc.returncode != 0:
        return False, error_row(_tail(proc.stderr) or f"exit code {proc.returncode}")
    meta["status"] = "ok"
    peak = parse_peak_rss_mb(report_text)
    meta["peak_rss_mb"] = "" if peak is None else str(peak)
    rows = annotate_rows(proc.stdout, meta)
    if not rows:
        tail = _tail(proc.stderr)
        msg = "llama-bench saiu com 0 mas sem linhas CSV"
        return False, error_row(f"{msg}\n{tail}" if tail else msg)
    return True, rows


def main(argv: list[str]) -> int:
    args = _parse_args(argv)

    try:
        grid = load_grid(args.grid)
    except (GridError, OSError) as e:
        print(f"grade inválida: {e}", file=sys.stderr)
        return 2
    models = list(grid.models)
    if args.only:
        unknown = set(args.only) - {m.id for m in models}
        if unknown:
            print(f"modelos desconhecidos em --only: {', '.join(sorted(unknown))}", file=sys.stderr)
            return 2
        models = [m for m in models if m.id in args.only]

    try:
        lock = open(args.lock_file, "a")
    except OSError as e:
        print(f"não foi possível abrir o lock {args.lock_file}: {e}", file=sys.stderr)
        return 2
    with lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("outra execução em andamento", file=sys.stderr)
            return 3

        env = collect_env(args.build_info)
        swap = env.get("swap_active")
        if not args.allow_swap:
            if swap is None:
                print("não foi possível ler o estado do swap (/proc/swaps); use --allow-swap para ignorar", file=sys.stderr)
                return 2
            if swap:
                print("swap ativo: desative com 'sudo swapoff -a'", file=sys.stderr)
                return 2

        run_id = _utc_now().strftime("%Y%m%dT%H%M%SZ")
        args.out_dir.mkdir(parents=True, exist_ok=True)
        (args.out_dir / f"env-{run_id}.json").write_text(json.dumps(env, indent=2, ensure_ascii=False))
        csv_path = args.out_dir / f"bench-{run_id}.csv"

        failed = False
        for i, spec in enumerate(models, 1):
            ok, rows = _run_model(spec, args, grid, env, run_id)
            append_results(rows, csv_path)
            failed = failed or not ok
            print(f"[{i}/{len(models)}] {spec.id} ... {'ok' if ok else 'error'}", file=sys.stderr)
        return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
