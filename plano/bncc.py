"""Importação das habilidades de Língua Portuguesa do 6º/7º ano (bncc-dados) para SQLite.

Recorte: códigos EF06LP, EF07LP, EF67LP e EF69LP cujo campo `anos` contém 6 ou 7. As EF69LP valem
também para o 6º e 7º (`anos` = [6, 7, 8, 9]), por isso entram. Só o documento bncc-2018.

    python3 -m plano.bncc --json <ef.json do bncc-dados> --db data/bncc.sqlite
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

PREFIXOS = ("EF06LP", "EF07LP", "EF67LP", "EF69LP")
ANOS_ALVO = {6, 7}
DOCUMENTO = "bncc-2018"

SCHEMA = """
CREATE TABLE IF NOT EXISTS habilidade (
    codigo TEXT PRIMARY KEY,
    ano TEXT NOT NULL,
    componente TEXT NOT NULL,
    pratica_de_linguagem TEXT,
    campo_de_atuacao TEXT,
    objeto_de_conhecimento TEXT,
    descricao_oficial TEXT NOT NULL,
    vigencia TEXT,
    documento TEXT NOT NULL
)
"""


def _walk(node):
    if isinstance(node, dict):
        if "codigo" in node:
            yield node
        for v in node.values():
            yield from _walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v)


def _nomes(data) -> dict[str, str]:
    """id -> nome legível, de qualquer dict do arquivo com as chaves `id` e `nome` (contextos_organizacao)."""
    nomes = {}
    stack = [data]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            if isinstance(node.get("id"), str) and isinstance(node.get("nome"), str):
                nomes[node["id"]] = node["nome"]
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return nomes


def _linha(h: dict, nomes: dict[str, str]) -> dict:
    org = h.get("organizacao") or {}
    nome = lambda i: nomes.get(i, i)  # noqa: E731 - sem nome no dataset, cai no próprio id
    campos = [nome(c) for c in org.get("campos_atuacao") or []]
    objetos = [nome(o) for o in h.get("objetos_conhecimento") or []]
    return {
        "codigo": h["codigo"],
        "ano": ",".join(str(a) for a in h.get("anos", [])),
        "componente": h.get("componente", ""),
        "pratica_de_linguagem": nome(org["pratica_linguagem"]) if org.get("pratica_linguagem") else "",
        "campo_de_atuacao": "; ".join(campos),
        "objeto_de_conhecimento": "; ".join(objetos),
        "descricao_oficial": h.get("texto", ""),
        "vigencia": (h.get("vigencia") or {}).get("status", ""),
        "documento": h.get("documento", ""),
    }


def extract(data) -> list[dict]:
    """Habilidades do recorte, na ordem em que aparecem no arquivo (uma vez cada)."""
    nomes = _nomes(data)
    vistos = set()
    saida = []
    for h in _walk(data):
        codigo = h.get("codigo")
        if not isinstance(codigo, str) or not codigo.startswith(PREFIXOS):
            continue
        if h.get("documento") != DOCUMENTO:
            continue
        if not ANOS_ALVO & set(h.get("anos") or []):
            continue
        if codigo in vistos:
            continue
        vistos.add(codigo)
        saida.append(_linha(h, nomes))
    return saida


def build_db(json_path: Path, db_path: Path) -> int:
    """Recria a tabela `habilidade` a partir do JSON. Reimportar não duplica linhas."""
    data = json.loads(Path(json_path).read_text(encoding="utf-8"))
    linhas = extract(data)
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    try:
        con.execute("DROP TABLE IF EXISTS habilidade")
        con.execute(SCHEMA)
        con.executemany(
            "INSERT INTO habilidade VALUES (:codigo, :ano, :componente, :pratica_de_linguagem, "
            ":campo_de_atuacao, :objeto_de_conhecimento, :descricao_oficial, :vigencia, :documento)",
            linhas,
        )
        con.commit()
    finally:
        con.close()
    return len(linhas)


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="plano.bncc")
    p.add_argument("--json", type=Path, required=True)
    p.add_argument("--db", type=Path, required=True)
    args = p.parse_args(argv)
    n = build_db(args.json, args.db)
    print(f"{n} habilidades gravadas em {args.db}")
    return 0 if n else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
