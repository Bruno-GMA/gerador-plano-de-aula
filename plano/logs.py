"""Tabela de log das gerações (CLAUDE.md §7): uma linha por geração; é o dado da fase 2.

    python3 -m plano.logs exportar --db /srv/gerador/data/logs.sqlite --saida logs.csv
    python3 -m plano.logs avaliar --db ... --id 12 --usavel sim --dificuldade 2 [--comentario "..."]

`difficulty` mede o esforço de uso da professora para usar o plano (1 a 5).
"""
import argparse
import csv
import json
import sqlite3
import sys
from pathlib import Path

COLUNAS = (
    "id", "timestamp_utc", "status", "erro", "host", "app_commit", "template_id", "turma", "etapa", "periodo",
    "input_text", "extracted_params", "candidate_codes", "raw_codes", "chosen_codes", "model", "quantization",
    "llamacpp_commit", "threads", "ctx_size", "thinking", "bncc_versao", "prompt_tokens", "gen_tokens", "ttft_ms",
    "tokens_per_s", "total_ms", "peak_rss_mb", "loadavg_1m", "bench_em_execucao", "output_json", "output_final_json",
    "field_lengths", "aparados", "no_teto", "usable", "difficulty", "comment",
)
COLUNAS_JSON = frozenset(
    {"extracted_params", "candidate_codes", "raw_codes", "chosen_codes", "output_final_json", "field_lengths",
     "aparados", "no_teto"}
)
_INTEIRAS = frozenset({"threads", "ctx_size", "thinking", "prompt_tokens", "gen_tokens", "bench_em_execucao", "usable",
                       "difficulty"})
_REAIS = frozenset({"ttft_ms", "tokens_per_s", "total_ms", "peak_rss_mb", "loadavg_1m"})


def _tipo(coluna: str) -> str:
    if coluna == "id":
        return "INTEGER PRIMARY KEY AUTOINCREMENT"
    if coluna in _INTEIRAS:
        return "INTEGER"
    if coluna in _REAIS:
        return "REAL"
    return "TEXT"


SCHEMA = "CREATE TABLE IF NOT EXISTS geracao (\n    " + ",\n    ".join(f"{c} {_tipo(c)}" for c in COLUNAS) + "\n)"


def _conectar_existente(db_path: Path) -> sqlite3.Connection:
    """Abre um banco que já precisa existir (não cria arquivo vazio por engano)."""
    return sqlite3.connect(Path(db_path).resolve().as_uri() + "?mode=rw", uri=True)


def abrir(db_path: Path) -> sqlite3.Connection:
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.execute(SCHEMA)
    con.commit()
    return con


def _valor(coluna: str, valor):
    if valor is None:
        return None
    if coluna in COLUNAS_JSON:
        return json.dumps(valor, ensure_ascii=False)
    if isinstance(valor, bool):
        return int(valor)
    return valor


def gravar(con: sqlite3.Connection, linha: dict) -> int:
    desconhecidas = set(linha) - set(COLUNAS[1:])
    if desconhecidas:
        raise ValueError(f"colunas desconhecidas: {', '.join(sorted(desconhecidas))}")
    colunas = [c for c in COLUNAS[1:] if c in linha]
    cur = con.execute(
        f"INSERT INTO geracao ({', '.join(colunas)}) VALUES ({', '.join('?' for _ in colunas)})",
        [_valor(c, linha[c]) for c in colunas],
    )
    con.commit()
    return cur.lastrowid


def exportar_csv(db_path: Path, saida: Path) -> int:
    con = sqlite3.connect(Path(db_path).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        linhas = con.execute(f"SELECT {', '.join(COLUNAS)} FROM geracao ORDER BY id").fetchall()
    finally:
        con.close()
    with Path(saida).open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLUNAS)
        w.writerows(linhas)
    return len(linhas)


def registrar_avaliacao(db_path: Path, id: int, usable: bool, difficulty: int, comment: str | None) -> None:
    if not 1 <= difficulty <= 5:
        raise ValueError(f"dificuldade deve ser de 1 a 5 (veio {difficulty})")
    con = _conectar_existente(db_path)
    try:
        achado = con.execute("SELECT status FROM geracao WHERE id = ?", (id,)).fetchone()
        if achado is None:
            raise ValueError(f"geração {id} não existe")
        if achado[0] != "ok":
            # % de planos usáveis só conta planos que chegaram à professora
            raise ValueError(f"geração {id} tem status {achado[0]}; só gerações com status ok são avaliadas")
        con.execute(
            "UPDATE geracao SET usable = ?, difficulty = ?, comment = ? WHERE id = ?",
            (int(usable), difficulty, comment, id),
        )
        con.commit()
    finally:
        con.close()


def _usavel(texto: str) -> bool:
    valores = {"sim": True, "nao": False, "não": False}
    if texto.lower() not in valores:
        raise ValueError(f"--usavel deve ser 'sim' ou 'nao' (veio {texto!r})")
    return valores[texto.lower()]


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="plano.logs")
    sub = p.add_subparsers(dest="comando", required=True)
    e = sub.add_parser("exportar", help="exporta todas as gerações para CSV")
    e.add_argument("--db", type=Path, required=True)
    e.add_argument("--saida", type=Path, required=True)
    a = sub.add_parser("avaliar", help="registra a avaliação da professora para uma geração")
    a.add_argument("--db", type=Path, required=True)
    a.add_argument("--id", type=int, required=True)
    a.add_argument("--usavel", required=True, help="sim ou nao")
    a.add_argument("--dificuldade", type=int, required=True, help="esforço de uso, 1 a 5")
    comentario = a.add_mutually_exclusive_group()
    comentario.add_argument("--comentario")
    comentario.add_argument("--comentario-stdin", action="store_true",
                            help="lê o comentário do stdin (texto da professora fora da linha de comando)")
    args = p.parse_args(argv)
    if getattr(args, "comentario_stdin", False):
        args.comentario = sys.stdin.read().strip() or None
    try:
        if args.comando == "exportar":
            n = exportar_csv(args.db, args.saida)
            print(f"{n} gerações exportadas para {args.saida}")
        else:
            registrar_avaliacao(args.db, args.id, _usavel(args.usavel), args.dificuldade, args.comentario)
            print(f"avaliação da geração {args.id} registrada")
    except ValueError as err:
        print(f"erro: {err}", file=sys.stderr)
        return 2
    except (sqlite3.Error, OSError) as err:
        print(f"erro ao abrir o banco {args.db}: {err}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
