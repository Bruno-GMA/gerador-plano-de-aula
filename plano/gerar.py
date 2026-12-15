"""Gera um plano de ponta a ponta e grava uma linha de log (CLAUDE.md §6 e §7).

    python3 -m plano.gerar --template plano-unidade-neopolis --turma "6º ano" --etapa "2º bimestre" \
      --texto "..." --bncc-db /srv/gerador/data/bncc.sqlite --logs-db /srv/gerador/data/logs.sqlite

Com `--stream-json --texto-stdin` (modo da tela): o texto vem pelo stdin (nunca na linha de comando) e o stdout tem um
JSON por linha: `candidatas`, `trecho`s e, sempre por último, `fim` {status, log_id, plano, erro, avisos}.

Saída: 0 ok; 1 sem candidatas ou saída inválida; 2 entrada inválida; 3 servidor ou banco inacessível.
"""
import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

from plano.pipeline import BancoInacessivel, Config, Entrada, EntradaInvalida, gerar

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


def _emitir(evento: dict) -> None:
    print(json.dumps(evento, ensure_ascii=False), flush=True)


def _fim(status: str, log_id: int | None = None, plano: dict | None = None, erro: str = "",
         avisos: list[str] | None = None) -> None:
    _emitir({"tipo": "fim", "status": status, "log_id": log_id, "plano": plano, "erro": erro, "avisos": avisos or []})


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="plano.gerar")
    p.add_argument("--template", required=True, help="ex.: plano-unidade-neopolis ou plano-semanal-penedo")
    p.add_argument("--turma", required=True, help="'6º ano' ou '7º ano'")
    p.add_argument("--etapa", help="plano de Unidade, ex.: '2º bimestre'")
    p.add_argument("--periodo", help="plano semanal, ex.: '30/11 a 04/12'")
    texto = p.add_mutually_exclusive_group(required=True)
    texto.add_argument("--texto", help="como a professora pensou a aula (sem nomes de alunos)")
    texto.add_argument("--texto-stdin", action="store_true", help="lê o texto do stdin (UTF-8), fora da linha de comando")
    p.add_argument("--stream-json", action="store_true", help="eventos NDJSON no stdout (modo da tela)")
    p.add_argument("--url", default=os.environ.get("LLAMA_URL") or "http://127.0.0.1:8080", help="padrão: $LLAMA_URL")
    p.add_argument("--bncc-db", type=Path, default=Path("data/bncc.sqlite"))
    p.add_argument("--logs-db", type=Path, default=Path("data/logs.sqlite"))
    p.add_argument("-k", type=int, default=8)
    p.add_argument("--llama-pid", type=int)
    p.add_argument("--proc-root", type=Path, help="no contêiner, o /proc do host montado (ex.: /host/proc)")
    p.add_argument("--build-info", type=Path)
    p.add_argument("--bench-lock", type=Path)
    p.add_argument("--host", help="hostname a gravar no log (no contêiner, o da VPS)")
    args = p.parse_args(argv)

    opcionais = {k: v for k in ("proc_root", "build_info", "bench_lock", "host")
                 if (v := getattr(args, k)) is not None}
    cfg = _config_do_host(
        url=args.url, bncc_db=args.bncc_db, logs_db=args.logs_db, k=args.k, llama_pid=args.llama_pid, **opcionais
    )
    texto_livre = sys.stdin.read() if args.texto_stdin else args.texto
    entrada = Entrada(args.template, args.turma, texto_livre, args.etapa, args.periodo)
    try:
        r = gerar(entrada, cfg, ao_evento=_emitir if args.stream_json else None)
    except EntradaInvalida as e:
        print(f"erro: {e}", file=sys.stderr)
        if args.stream_json:
            _fim("entrada_invalida", erro=str(e))
        return 2
    except BancoInacessivel as e:
        print(f"erro: {e}", file=sys.stderr)
        if args.stream_json:
            _fim("erro_servidor", erro=str(e))
        return 3
    except (sqlite3.Error, OSError) as e:  # banco que abriu mas falhou depois (ex.: disco cheio ao gravar o log)
        erro = f"erro de banco ou arquivo: {type(e).__name__}: {e}"
        print(f"erro: {erro}", file=sys.stderr)
        if args.stream_json:
            _fim("erro_servidor", erro=erro)
        return 3

    if args.stream_json:
        _fim(r.status, r.log_id, r.plano, r.erro, r.avisos)
        return CODIGOS[r.status]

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
