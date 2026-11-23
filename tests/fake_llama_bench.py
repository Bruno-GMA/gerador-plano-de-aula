#!/usr/bin/env python3
"""Falso llama-bench para testes: imprime o CSV da fixture; falha se o modelo contém 'boom'."""
import sys
from pathlib import Path

args = sys.argv[1:]
model = args[args.index("-m") + 1] if "-m" in args else ""
if "boom" in model:
    print("erro simulado: falha ao carregar o modelo", file=sys.stderr)
    sys.exit(1)
if "empty" in model:
    sys.exit(0)
sys.stdout.write((Path(__file__).resolve().parent / "fixtures" / "llama_bench.csv").read_text())
