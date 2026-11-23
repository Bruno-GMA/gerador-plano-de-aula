"""Carrega e valida a grade de benchmark (TOML)."""
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

ALLOWED_QUANTS = ("Q4_K_M", "Q4_0", "Q5_K_M", "Q8_0")
_SHA256_RE = re.compile(r"[0-9a-fA-F]{64}")
_MODEL_FIELDS = ("id", "family", "quant", "hf_repo", "hf_file", "sha256")


class GridError(ValueError):
    pass


@dataclass(frozen=True)
class BenchParams:
    pp: int
    tg: int
    repetitions: int
    threads: tuple[int, ...]


@dataclass(frozen=True)
class ModelSpec:
    id: str
    family: str
    quant: str
    hf_repo: str
    hf_file: str
    sha256: str


@dataclass(frozen=True)
class Grid:
    params: BenchParams
    models: tuple[ModelSpec, ...]


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _parse_params(raw: dict) -> BenchParams:
    for key in ("pp", "tg", "repetitions"):
        v = raw.get(key)
        if not _is_int(v) or v < 1:
            raise GridError(f"[bench] {key} deve ser inteiro >= 1 (recebido: {v!r})")
    threads = raw.get("threads")
    if (
        not isinstance(threads, list)
        or not threads
        or not all(_is_int(t) and t >= 1 for t in threads)
    ):
        raise GridError(f"[bench] threads deve ser lista não vazia de inteiros >= 1 (recebido: {threads!r})")
    return BenchParams(raw["pp"], raw["tg"], raw["repetitions"], tuple(threads))


def _parse_model(raw: dict) -> ModelSpec:
    for field in _MODEL_FIELDS:
        v = raw.get(field)
        if not isinstance(v, str) or not v:
            raise GridError(f"[[models]] campo {field!r} ausente ou inválido (modelo: {raw.get('id')!r})")
    if raw["quant"] not in ALLOWED_QUANTS:
        raise GridError(
            f"quantização não permitida: {raw['quant']!r} (modelo {raw['id']!r}); permitidas: {', '.join(ALLOWED_QUANTS)}"
        )
    if not _SHA256_RE.fullmatch(raw["sha256"]):
        raise GridError(f"sha256 inválido para o modelo {raw['id']!r}: deve ter 64 caracteres hexadecimais")
    return ModelSpec(**{f: raw[f] for f in _MODEL_FIELDS})


def load_grid(path: Path) -> Grid:
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise GridError(f"TOML inválido em {path}: {e}") from e
    if not isinstance(data.get("bench"), dict):
        raise GridError("seção [bench] ausente")
    params = _parse_params(data["bench"])
    raw_models = data.get("models")
    if not isinstance(raw_models, list) or not raw_models:
        raise GridError("nenhum [[models]] definido")
    models = tuple(_parse_model(m) for m in raw_models)
    seen = set()
    for m in models:
        if m.id in seen:
            raise GridError(f"id de modelo duplicado: {m.id!r}")
        seen.add(m.id)
    return Grid(params, models)


def build_command(llama_bench: Path, model_path: Path, params: BenchParams) -> list[str]:
    """Flags provisórias: conferir contra `llama-bench --help` (Task 5)."""
    return [
        str(llama_bench),
        "-m", str(model_path),
        "-p", str(params.pp),
        "-n", str(params.tg),
        "-r", str(params.repetitions),
        "-t", ",".join(str(t) for t in params.threads),
        "-o", "csv",
    ]
