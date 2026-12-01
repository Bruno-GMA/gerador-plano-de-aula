"""O processo do `llama-server` visto pelo `/proc` do host: pid, parâmetros de partida e pico de memória.

Só funciona com o cliente no mesmo host do servidor (é o caso da VPS); fora disso os campos ficam nulos.
"""
import re
import threading
from pathlib import Path

PROC = Path("/proc")
NOME = "llama-server"
_VMRSS = re.compile(r"^VmRSS:\s+(\d+)\s+kB", re.MULTILINE)


def achar_pid_llama(proc_root: Path = PROC) -> int | None:
    pids = []
    for d in Path(proc_root).iterdir():
        if not d.name.isdigit():
            continue
        try:
            comm = (d / "comm").read_text().strip()
        except OSError:
            continue
        if comm == NOME:
            pids.append(int(d.name))
    if len(pids) > 1:
        raise ValueError(f"mais de um {NOME} rodando ({', '.join(map(str, sorted(pids)))}); use --llama-pid")
    return pids[0] if pids else None


def ler_cmdline(pid: int, proc_root: Path = PROC) -> list[str]:
    try:
        bruto = (Path(proc_root) / str(pid) / "cmdline").read_bytes()
    except OSError:
        return []
    return [a.decode(errors="replace") for a in bruto.split(b"\0") if a]


def _valor_de(cmdline: list[str], *flags: str) -> str | None:
    for i, arg in enumerate(cmdline):
        if arg in flags and i + 1 < len(cmdline):
            return cmdline[i + 1]
        for flag in flags:
            if arg.startswith(flag + "="):
                return arg.split("=", 1)[1]
    return None


def parametros_do_servidor(cmdline: list[str]) -> dict:
    """`threads` de `-t/--threads`; `thinking` = False com `--reasoning-budget 0`, True com outro valor, None sem a flag."""
    threads = _valor_de(cmdline, "-t", "--threads")
    budget = _valor_de(cmdline, "--reasoning-budget")
    return {
        "threads": int(threads) if threads and threads.lstrip("-").isdigit() else None,
        "thinking": None if budget is None else budget.strip() != "0",
    }


class AmostradorRss:
    """Lê VmRSS do processo numa thread enquanto o bloco `with` roda; `pico_mb` = maior valor visto (MB)."""

    def __init__(self, pid: int | None, proc_root: Path = PROC, intervalo: float = 0.1):
        self.pid = pid
        self.status = Path(proc_root) / str(pid) / "status" if pid is not None else None
        self.intervalo = intervalo
        self._pico_kb: int | None = None
        self._parar = threading.Event()
        self._thread: threading.Thread | None = None

    def _ler(self) -> None:
        try:
            m = _VMRSS.search(self.status.read_text())
        except OSError:
            return
        if m:
            kb = int(m.group(1))
            if self._pico_kb is None or kb > self._pico_kb:
                self._pico_kb = kb

    def _rodar(self) -> None:
        while not self._parar.is_set():
            self._ler()
            self._parar.wait(self.intervalo)

    def __enter__(self) -> "AmostradorRss":
        if self.status is not None:
            self._thread = threading.Thread(target=self._rodar, daemon=True)
            self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        if self._thread is not None:
            self._parar.set()
            self._thread.join()
            self._ler()

    @property
    def pico_mb(self) -> float | None:
        return None if self._pico_kb is None else round(self._pico_kb / 1024, 1)
