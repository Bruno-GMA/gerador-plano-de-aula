"""Coleta do ambiente registrado junto de cada execução do benchmark."""
import json
import platform
import socket
import subprocess
from datetime import datetime, timezone
from pathlib import Path

_FEATURES = ("asimd", "asimddp", "i8mm", "sve")


def parse_lscpu(text: str) -> dict:
    fields = {}
    for line in text.splitlines():
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip()] = value.strip()
    cpus = fields.get("CPU(s)")
    return {
        "architecture": fields.get("Architecture"),
        "model_name": fields.get("Model name"),
        "cpus": int(cpus) if cpus and cpus.isdigit() else None,
        "flags": fields.get("Flags", "").split(),
    }


def cpu_features(flags: list[str]) -> dict[str, bool]:
    present = set(flags)
    return {name: name in present for name in _FEATURES}


def swap_active(proc_swaps_text: str) -> bool:
    lines = [ln for ln in proc_swaps_text.splitlines() if ln.strip()]
    return len(lines) > 1


def _read_text(path: str | Path) -> str | None:
    try:
        return Path(path).read_text()
    except OSError:
        return None


def _run_lscpu() -> str | None:
    try:
        return subprocess.run(
            ["lscpu"], capture_output=True, text=True, check=True, timeout=10
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None


def _parse_os_release(text: str) -> dict:
    result = {}
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if sep and key.strip() and not key.startswith("#"):
            result[key.strip()] = value.strip().strip('"').strip("'")
    return result


def _parse_loadavg(text: str) -> list[float]:
    return [float(x) for x in text.split()[:3]]


def collect_env(build_info_path: Path) -> dict:
    """Coleta o ambiente; chaves ilegíveis ficam como None (o runner decide o que é fatal)."""
    os_release = _read_text("/etc/os-release")
    loadavg = _read_text("/proc/loadavg")
    swaps = _read_text("/proc/swaps")
    lscpu_text = _run_lscpu()
    build_text = _read_text(build_info_path)
    lscpu = parse_lscpu(lscpu_text) if lscpu_text is not None else None
    try:
        llamacpp = json.loads(build_text) if build_text is not None else None
    except json.JSONDecodeError:
        llamacpp = None
    return {
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "hostname": socket.gethostname(),
        "os_release": _parse_os_release(os_release) if os_release is not None else None,
        "kernel": platform.release(),
        "lscpu": lscpu,
        "cpu_features": cpu_features(lscpu["flags"]) if lscpu else None,
        "loadavg": _parse_loadavg(loadavg) if loadavg is not None else None,
        "swap_active": swap_active(swaps) if swaps is not None else None,
        "llamacpp": llamacpp,
    }
