#!/usr/bin/env bash
# Sobe a tela localmente. Com --fake, usa um llama-server falso (scripts/llama_falso.py) e um banco de logs de
# desenvolvimento (data/logs-dev.sqlite), para não misturar com dados reais.
#   scripts/dev-web.sh --fake        # sem modelo
#   scripts/dev-web.sh               # com um llama-server de verdade em $LLAMA_URL (padrão 127.0.0.1:8080)
set -euo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
cd "$RAIZ"
[ -f data/bncc.sqlite ] || { echo "falta data/bncc.sqlite: rode a importação da BNCC (README)" >&2; exit 1; }

if [ "${1:-}" = "--fake" ]; then
  python3 scripts/llama_falso.py --porta 8089 &
  FALSO=$!
  trap 'kill $FALSO 2>/dev/null' EXIT
  export LLAMA_URL=http://127.0.0.1:8089 LOGS_DB=data/logs-dev.sqlite
fi

export APP_RAIZ="$RAIZ" BNCC_DB="${BNCC_DB:-data/bncc.sqlite}" LOGS_DB="${LOGS_DB:-data/logs.sqlite}"
cd web
npm run dev
