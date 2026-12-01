"""Gera um plano de ponta a ponta e grava uma linha de log (CLAUDE.md §6 e §7).

    python3 -m plano.gerar --template plano-unidade-neopolis --turma "6º ano" --etapa "2º bimestre" \
      --texto "..." --bncc-db /srv/gerador/data/bncc.sqlite --logs-db /srv/gerador/data/logs.sqlite

Saída: 0 ok; 1 sem candidatas ou saída inválida; 2 entrada inválida; 3 servidor ou banco inacessível.
"""
import argparse
import sqlite3
import sys
from pathlib import Path

from plano.pipeline import Config, Entrada, EntradaInvalida, gerar

CODIGOS = {"ok": 0, "sem_candidatas": 1, "saida_invalida": 1, "erro_servidor": 3}


def _config_do_host(**kw) -> Config:
    """Config com os caminhos reais do host (/proc, build-info, lock do benchmark). Ponto de troca nos testes."""
    return Config(**kw)


def _imprimir(plano: dict) -> None:
    cabecalho = " · ".join(f"{k}: {v}" for k, v in plano["cabecalho"].items())
    print(f"{plano['template_id']} · {cabecalho}")
    print("Habilidades:")
    for h in plano["habilidades"]:
        print(f"  {h['codigo']} — {h['descricao_oficial']}")
    for c in plano["campos"]:
        print(f"{c['rotulo']}: {c['texto']}")


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="plano.gerar")
    p.add_argument("--template", required=True, help="ex.: plano-unidade-neopolis ou plano-semanal-penedo")
    p.add_argument("--turma", required=True, help="'6º ano' ou '7º ano'")
    p.add_argument("--etapa", help="plano de Unidade, ex.: '2º bimestre'")
    p.add_argument("--periodo", help="plano semanal, ex.: '30/11 a 04/12'")
    p.add_argument("--texto", required=True, help="como a professora pensou a aula (sem nomes de alunos)")
    p.add_argument("--url", default="http://127.0.0.1:8080")
    p.add_argument("--bncc-db", type=Path, default=Path("data/bncc.sqlite"))
    p.add_argument("--logs-db", type=Path, default=Path("data/logs.sqlite"))
    p.add_argument("-k", type=int, default=8)
    p.add_argument("--llama-pid", type=int)
    args = p.parse_args(argv)

    cfg = _config_do_host(
        url=args.url, bncc_db=args.bncc_db, logs_db=args.logs_db, k=args.k, llama_pid=args.llama_pid
    )
    entrada = Entrada(args.template, args.turma, args.texto, args.etapa, args.periodo)
    try:
        r = gerar(entrada, cfg)
    except EntradaInvalida as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    except (sqlite3.Error, OSError) as e:
        print(f"erro ao abrir um banco: {e}", file=sys.stderr)
        return 3

    if r.status == "ok":
        _imprimir(r.plano)
        for linha in r.avisos:
            print(linha, file=sys.stderr)
        print(f"log: {r.log_id}")
    elif r.status == "sem_candidatas":
        print(f"{r.erro}. Descreva um pouco mais (gênero textual, atividades). log: {r.log_id}", file=sys.stderr)
    else:
        print(f"{r.status}: {r.erro} (log: {r.log_id})", file=sys.stderr)
    return CODIGOS[r.status]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
