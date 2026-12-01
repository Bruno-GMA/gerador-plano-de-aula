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


CONECTIVOS = {
    "a", "o", "as", "os", "um", "uma", "de", "da", "do", "das", "dos", "em", "na", "no", "nas", "nos",
    "e", "ou", "para", "com", "por", "que",
}
_FIM_DE_FRASE = ".!?"
_PONTUACAO_SOLTA = " ,;:-–"


def _limpar_fim(texto: str) -> str:
    """Tira pontuação solta e conectivos pendurados no fim ("... escola e", "... notícia para")."""
    while True:
        novo = texto.rstrip(_PONTUACAO_SOLTA)
        partes = novo.rsplit(" ", 1)
        if len(partes) == 2 and partes[1].lower() in CONECTIVOS:
            novo = partes[0]
        if novo == texto:
            return texto
        texto = novo


def cortar_no_limite(texto: str, limite: int) -> str:
    """Corta em `limite` caracteres sem partir palavra: prefere a última frase inteira (se passar da
    metade do limite), senão a última palavra inteira sem conectivo pendurado. Nunca devolve vazio."""
    if len(texto) <= limite:
        return texto
    janela = texto[:limite]
    fim_da_janela_e_borda = texto[limite].isspace()
    frases = [
        i
        for i, c in enumerate(janela)
        if c in _FIM_DE_FRASE and (janela[i + 1 : i + 2].isspace() or (i == limite - 1 and fim_da_janela_e_borda))
    ]
    if frases and frases[-1] + 1 >= limite / 2:
        return janela[: frases[-1] + 1]
    if fim_da_janela_e_borda:
        corte = janela
    elif " " in janela:
        corte = janela.rsplit(" ", 1)[0]
    else:
        return janela
    corte = _limpar_fim(corte)
    return corte or janela


def aparar_campos(output: dict, template: dict) -> tuple[dict, list[str]]:
    """Aplica `x-template.limite_rigido` (limite da professora): corta o que passou, sem mutar o original."""
    limites = template["x-template"].get("limite_rigido", {})
    novo = dict(output)
    aparados = []
    for campo, limite in limites.items():
        valor = output.get(campo)
        if isinstance(valor, str) and len(valor) > limite:
            novo[campo] = cortar_no_limite(valor, limite)
            aparados.append(campo)
    return novo, aparados
