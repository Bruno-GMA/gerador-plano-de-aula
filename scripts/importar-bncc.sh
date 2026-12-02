#!/usr/bin/env bash
# Roda NA VPS: baixa o recorte da BNCC do commit fixado do bncc-dados, confere o hash e importa para
# /srv/gerador/data/bncc.sqlite. Dados: bncc.dev (mantido pela Profy), CC BY 4.0, versão dados-2026.08.
set -euo pipefail

APP=/srv/gerador/app
DATA=/srv/gerador/data
COMMIT=7f70ff1de33c4a1cc2ed18604a45fa5c4678494f
BLOB_ESPERADO=fd4250a52f2d9e605e612fada873ee478972154e
VERSAO=dados-2026.08
URL="https://raw.githubusercontent.com/bncc-dev/bncc-dados/$COMMIT/dados/bncc-2018/ensino-fundamental.json"

mkdir -p "$DATA/bncc-src"
SRC="$DATA/bncc-src/ensino-fundamental.json"
curl -fsSL -o "$SRC.tmp" "$URL"
BLOB=$(cd "$APP" && python3 -c 'import sys; from plano.bncc import blob_sha1; print(blob_sha1(sys.argv[1]))' "$SRC.tmp")
if [ "$BLOB" != "$BLOB_ESPERADO" ]; then
  echo "erro: hash do arquivo baixado ($BLOB) difere do esperado ($BLOB_ESPERADO); nada importado" >&2
  rm -f "$SRC.tmp"
  exit 1
fi
mv "$SRC.tmp" "$SRC"
cd "$APP" && python3 -m plano.bncc --json "$SRC" --db "$DATA/bncc.sqlite" --versao "$VERSAO"
