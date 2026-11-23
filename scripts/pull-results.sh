#!/usr/bin/env bash
# Traz os resultados do benchmark da VPS para results/ (também é o backup fora da VPS).
# Sem --delete: a cópia local nunca perde arquivos.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$REPO/.env"
[ -f "$ENV_FILE" ] || { echo "erro: $ENV_FILE não existe (copie de .env.example)" >&2; exit 1; }
set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a
: "${VPS_HOST:?erro: VPS_HOST vazio em .env}"
: "${VPS_USER:?erro: VPS_USER vazio em .env}"

mkdir -p "$REPO/results"
rsync -av "$VPS_USER@$VPS_HOST:/srv/gerador/results/" "$REPO/results/"
