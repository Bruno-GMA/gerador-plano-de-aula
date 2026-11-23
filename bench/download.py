"""Download de modelos GGUF do Hugging Face com verificação de sha256 em streaming."""
import hashlib
import os
import urllib.request
from pathlib import Path
from typing import Callable

from bench.grid import ModelSpec

CHUNK = 1024 * 1024  # 1 MiB
USER_AGENT = "gerador-bench/0.1"


class ChecksumError(RuntimeError):
    pass


def hf_url(spec: ModelSpec) -> str:
    return f"https://huggingface.co/{spec.hf_repo}/resolve/main/{spec.hf_file}"


def _sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(CHUNK):
            h.update(chunk)
    return h.hexdigest()


def _urllib_fetch(url: str, dest: Path) -> None:
    headers = {"User-Agent": USER_AGENT}
    token = os.environ.get("HF_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp, open(dest, "wb") as out:
        while chunk := resp.read(CHUNK):
            out.write(chunk)


def ensure_model(
    spec: ModelSpec,
    models_dir: Path,
    fetch: Callable[[str, Path], None] = _urllib_fetch,
) -> Path:
    models_dir = Path(models_dir)
    models_dir.mkdir(parents=True, exist_ok=True)
    final = models_dir / spec.hf_file
    expected = spec.sha256.lower()
    if final.is_file() and _sha256_of(final) == expected:
        return final
    part = final.with_name(final.name + ".part")
    try:
        fetch(hf_url(spec), part)
        actual = _sha256_of(part)
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    if actual != expected:
        part.unlink(missing_ok=True)
        raise ChecksumError(
            f"sha256 incorreto para {spec.hf_file}: esperado {expected}, obtido {actual}"
        )
    os.replace(part, final)
    return final
