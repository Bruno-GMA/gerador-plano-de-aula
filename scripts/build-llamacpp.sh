#!/usr/bin/env bash
# Compila o llama.cpp nativamente (aarch64) no commit fixado em versions.env.
# Rodar como usuário normal, após setup-vps.sh:  bash scripts/build-llamacpp.sh
# Obs.: se a build gerar bibliotecas compartilhadas, os binários copiados as
# encontram via RUNPATH da árvore de build; por isso /opt/llama.cpp/src/build
# deve ser mantido.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=versions.env
source "$HERE/versions.env"
: "${LLAMACPP_REF:?LLAMACPP_REF ausente em versions.env}"

ROOT=/opt/llama.cpp
SRC="$ROOT/src"
OUT="$ROOT/$LLAMACPP_REF"
CMAKE_FLAGS=(-DGGML_NATIVE=ON -DCMAKE_BUILD_TYPE=Release)

if [[ ! -w "$ROOT" ]]; then
  echo "erro: $ROOT não é gravável por $USER; rode setup-vps.sh antes" >&2
  exit 1
fi

if [[ ! -d "$SRC/.git" ]]; then
  git clone https://github.com/ggml-org/llama.cpp "$SRC"
fi
git -C "$SRC" fetch origin "$LLAMACPP_REF" 2>/dev/null || git -C "$SRC" fetch origin
git -C "$SRC" checkout --detach "$LLAMACPP_REF"
if [[ "$(git -C "$SRC" rev-parse HEAD)" != "$LLAMACPP_REF" ]]; then
  echo "erro: HEAD não é $LLAMACPP_REF" >&2
  exit 1
fi

cmake -S "$SRC" -B "$SRC/build" "${CMAKE_FLAGS[@]}"
cmake --build "$SRC/build" -j 2 --target llama-bench llama-server llama-cli

mkdir -p "$OUT/bin" "$OUT/help"
for b in llama-bench llama-server llama-cli; do
  cp -f "$SRC/build/bin/$b" "$OUT/bin/$b"
done

DESCRIBE="$(git -C "$SRC" describe --always --tags)"
COMPILER="$(cc --version | head -n 1)"
python3 - "$OUT/build-info.json" "$LLAMACPP_REF" "$DESCRIBE" "$COMPILER" "${CMAKE_FLAGS[@]}" <<'PY'
import json
import sys
from datetime import datetime, timezone

path, commit, describe, compiler, *flags = sys.argv[1:]
info = {
    "commit": commit,
    "describe": describe,
    "built_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "cmake_flags": flags,
    "compiler": compiler,
}
with open(path, "w", encoding="utf-8") as f:
    json.dump(info, f, indent=2)
    f.write("\n")
PY

ln -sfn "$OUT" "$ROOT/current"

# --help pode sair em stdout ou stderr e retornar código != 0: capturar ambos.
"$OUT/bin/llama-bench" --help >"$OUT/help/llama-bench.txt" 2>&1 || true
"$OUT/bin/llama-server" --help >"$OUT/help/llama-server.txt" 2>&1 || true

echo "build ok: $OUT"
cat "$OUT/build-info.json"
echo "help dumps em $OUT/help/ (copiar para docs/llamacpp-help/$LLAMACPP_REF/)"
