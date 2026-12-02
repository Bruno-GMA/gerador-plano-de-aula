#!/usr/bin/env bash
# Traz uma cópia consistente do banco de logs da VPS para backup/ (backup fora da VPS, CLAUDE.md §9).
# Os logs têm o texto livre da professora: backup/ fica fora do git.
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

QUANDO=$(date -u +%Y%m%dT%H%M%SZ)
TMP="/tmp/gerador-logs-$QUANDO.sqlite"
# sqlite3.Connection.backup copia o banco de forma consistente mesmo com escrita em andamento
ssh "$VPS_USER@$VPS_HOST" "python3 -c 'import sqlite3,sys; s=sqlite3.connect(\"file:/srv/gerador/data/logs.sqlite?mode=ro\", uri=True); d=sqlite3.connect(sys.argv[1]); s.backup(d); d.close(); s.close()' $TMP"
mkdir -p "$REPO/backup"
rsync -av "$VPS_USER@$VPS_HOST:$TMP" "$REPO/backup/logs-$QUANDO.sqlite"
ssh "$VPS_USER@$VPS_HOST" "rm -f $TMP"
echo "backup: $REPO/backup/logs-$QUANDO.sqlite"
