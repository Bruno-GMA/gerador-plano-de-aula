"""Modelos de plano de aula (JSON Schema em schemas/) e funções para a geração restrita.

Cada modelo traz metadados em chaves `x-*` (rótulos, constantes) que nunca vão para o modelo de linguagem.
"""
import copy
import json
from pathlib import Path

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "schemas"

ENTRADA_ROTULOS = {"turma": "Turma", "etapa": "Etapa", "periodo": "Período"}


def load_template(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _strip_meta(node):
    if isinstance(node, dict):
        return {k: _strip_meta(v) for k, v in node.items() if not k.startswith("x-")}
    if isinstance(node, list):
        return [_strip_meta(v) for v in node]
    return node


def request_schema(template: dict, candidate_codes: list[str]) -> dict:
    """Schema enviado ao llama-server: sem metadados e com o enum das habilidades preenchido."""
    codes = list(dict.fromkeys(candidate_codes))
    if not codes:
        raise ValueError("nenhum código candidato")
    schema = _strip_meta(copy.deepcopy(template))
    schema["properties"]["habilidades"]["items"]["enum"] = codes
    return schema


def clean_codes(codes: list[str], candidate_codes: list[str]) -> list[str]:
    """Remove repetidos (uniqueItems não é suportado pela gramática) e códigos fora das candidatas."""
    allowed = set(candidate_codes)
    return [c for c in dict.fromkeys(codes) if c in allowed]


def field_lengths(output: dict, template: dict) -> dict[str, int]:
    """Tamanho em caracteres (não bytes, como o maxLength da gramática) de cada campo de texto."""
    return {
        name: len(output.get(name, ""))
        for name, prop in template["properties"].items()
        if prop.get("type") == "string"
    }


def alvo_por_campo(template: dict) -> dict[str, int]:
    """Alvo de caracteres de cada campo de texto: um inteiro para todos, ou um dict por campo."""
    alvo = template["x-template"]["alvo_caracteres"]
    campos = [n for n, prop in template["properties"].items() if prop.get("type") == "string"]
    if isinstance(alvo, int):
        return {n: alvo for n in campos}
    faltam = [n for n in campos if n not in alvo]
    if faltam:
        raise ValueError(f"alvo_caracteres sem campo {faltam[0]}")
    return {n: alvo[n] for n in campos}
