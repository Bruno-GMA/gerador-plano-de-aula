#!/usr/bin/env bash
# Prepara a VPS (Ubuntu, aarch64) para os benchmarks. Idempotente. Rodar com sudo:
#   sudo bash scripts/setup-vps.sh
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "erro: rode com sudo (sudo bash $0)" >&2
  exit 1
fi
if [[ -z "${SUDO_USER:-}" || "$SUDO_USER" == "root" ]]; then
  echo "erro: SUDO_USER ausente ou root; rode como usuário normal via sudo" >&2
  exit 1
fi

echo "== Pacotes =="
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y build-essential cmake git curl time python3 rsync tmux

echo "== Swap: desativando (benchmarks não podem usar swap) =="
swapoff -a
# Comenta somente linhas ativas cujo 3o campo (tipo) é "swap"; backup datado.
if awk '$1 !~ /^#/ && $3 == "swap" { found = 1 } END { exit !found }' /etc/fstab; then
  cp -a /etc/fstab "/etc/fstab.bak-$(date +%Y%m%d-%H%M%S)"
  awk '$1 !~ /^#/ && $3 == "swap" { print "#" $0; next } { print }' /etc/fstab > /etc/fstab.new
  cat /etc/fstab.new > /etc/fstab
  rm -f /etc/fstab.new
  echo "linhas de swap do /etc/fstab comentadas"
else
  echo "nenhuma linha de swap ativa no /etc/fstab"
fi
# Destrutivo e intencional (plano, passo 2): apaga o /swapfile para o swap não voltar.
if [[ -e /swapfile ]]; then
  rm -f /swapfile
  echo "/swapfile removido"
fi

echo "== Diretórios =="
mkdir -p /opt/llama.cpp /srv/gerador/models /srv/gerador/results /srv/gerador/app
chown "$SUDO_USER": /opt/llama.cpp /srv/gerador /srv/gerador/models /srv/gerador/results /srv/gerador/app

echo "== Timer noturno do benchmark (carga util, docs/ops/keepalive.md) =="
UNIT_SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/deploy/systemd"
if [[ -f "$UNIT_SRC/bench-nightly.service" && -f "$UNIT_SRC/bench-nightly.timer" ]]; then
  sed "s/__BENCH_USER__/$SUDO_USER/" "$UNIT_SRC/bench-nightly.service" > /etc/systemd/system/bench-nightly.service
  cp "$UNIT_SRC/bench-nightly.timer" /etc/systemd/system/bench-nightly.timer
  systemctl daemon-reload
  echo "unidades instaladas, timer NAO habilitado."
  echo "Habilite so depois de build-llamacpp.sh e da primeira execucao manual completa (baixa/verifica os modelos):"
  echo "  sudo systemctl enable --now bench-nightly.timer"
else
  echo "aviso: $UNIT_SRC nao encontrado (rode scripts/sync-code.sh); timer NAO instalado" >&2
fi

echo "== Python tomllib =="
python3 -c 'import tomllib' || { echo "erro: python3 >= 3.11 necessário (tomllib)" >&2; exit 1; }

echo "== lscpu =="
lscpu
echo "== /etc/os-release =="
cat /etc/os-release
echo "== swapon --show (deve ser vazio) =="
swapon --show
echo "== fim =="
