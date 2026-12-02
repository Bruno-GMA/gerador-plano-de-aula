"""Mede a pertinência da recuperação de habilidades contra exemplos rotulados.

Arquivo de exemplos (JSON): lista de {"texto": <texto livre>, "turma": "6º ano"|"7º ano", "codigos": [<códigos que a
professora escolheria>]}. O gabarito precisa vir da professora (sem nome de aluno); este script não o inventa.

    python3 -m plano.avaliar_recuperacao --db data/bncc.sqlite --exemplos exemplos.json --k 5 8
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

from plano.recuperacao import Indice, SemCandidatas, ano_da_turma


def validar_exemplos(indice: Indice, exemplos: list[dict]) -> None:
    for i, ex in enumerate(exemplos):
        if not str(ex.get("texto", "")).strip():
            raise ValueError(f"exemplo {i}: texto vazio")
        try:
            ano = ano_da_turma(str(ex.get("turma", "")))
        except ValueError as e:
            raise ValueError(f"exemplo {i}: {e}") from None
        codigos = ex.get("codigos") or []
        if not codigos:
            raise ValueError(f"exemplo {i}: sem códigos esperados")
        repetidos = sorted({c for c in codigos if codigos.count(c) > 1})
        if repetidos:
            raise ValueError(f"exemplo {i}: códigos repetidos: {', '.join(repetidos)}")
        validos = indice.codigos_do_ano(ano)
        desconhecidos = [c for c in codigos if c not in validos]
        if desconhecidos:
            raise ValueError(f"exemplo {i}: código desconhecido para {ex['turma']}: {', '.join(desconhecidos)}")


def avaliar(indice: Indice, exemplos: list[dict], ks: list[int]) -> dict:
    """recall@k (média de |esperados ∩ top-k| / |esperados|) e algum@k (fração com ao menos 1 acerto)."""
    if not exemplos:
        raise ValueError("nenhum exemplo")
    maior = max(ks)
    soma_recall = {k: 0.0 for k in ks}
    soma_algum = {k: 0 for k in ks}
    falhas = []
    for ex in exemplos:
        try:
            topo = [c.codigo for c in indice.candidatas(ex["texto"], ex["turma"], k=maior)]
        except SemCandidatas:
            topo = []
        esperados = ex["codigos"]
        for k in ks:
            acertos = set(esperados) & set(topo[:k])
            soma_recall[k] += len(acertos) / len(esperados)
            soma_algum[k] += 1 if acertos else 0
        faltando = [c for c in esperados if c not in topo[:maior]]
        if faltando:
            falhas.append(
                {"texto": ex["texto"], "turma": ex["turma"], "esperados": esperados, "faltando": faltando}
            )
    n = len(exemplos)
    return {
        "n": n,
        "ks": {k: {"recall": soma_recall[k] / n, "algum": soma_algum[k] / n} for k in ks},
        "falhas": falhas,
    }


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="plano.avaliar_recuperacao")
    p.add_argument("--db", type=Path, required=True)
    p.add_argument("--exemplos", type=Path, required=True)
    p.add_argument("--k", type=int, nargs="+", default=[5, 8])
    args = p.parse_args(argv)

    try:
        indice = Indice.desde_db(args.db)
        exemplos = json.loads(args.exemplos.read_text(encoding="utf-8"))
    except (sqlite3.Error, OSError) as e:
        print(f"erro ao ler o banco ou os exemplos: {e}", file=sys.stderr)
        return 3
    except ValueError as e:  # JSON mal formado
        print(f"erro: exemplos inválidos: {e}", file=sys.stderr)
        return 2
    try:
        validar_exemplos(indice, exemplos)
        r = avaliar(indice, exemplos, args.k)
    except ValueError as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    print(f"exemplos: {r['n']}")
    for k in args.k:
        print(f"recall@{k}={r['ks'][k]['recall']:.2f}  algum@{k}={r['ks'][k]['algum']:.2f}")
    for f in r["falhas"]:
        print(f"falta {', '.join(f['faltando'])} | {f['turma']} | {f['texto'][:80]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
