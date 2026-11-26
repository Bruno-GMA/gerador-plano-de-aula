#!/usr/bin/env bash
# Envia bench/, plano/, schemas/, scripts/ e deploy/ para /srv/gerador/app/ na VPS.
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

rsync -av --exclude '__pycache__' \
  "$REPO/bench" "$REPO/plano" "$REPO/schemas" "$REPO/scripts" "$REPO/deploy" \
  "$VPS_USER@$VPS_HOST:/srv/gerador/app/"
