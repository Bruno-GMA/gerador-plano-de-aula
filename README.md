# Gerador de Planos de Aula (BNCC) com SLM em CPU ARM

Fase 1: benchmark de SLMs quantizados (llama.cpp / `llama-bench`) em uma VPS ARM
(Oracle Always Free, 2 OCPU, 12 GB) para decidir a viabilidade do projeto.
Veja `CLAUDE.md` para o contexto completo.

## Testes

Requer Python >= 3.11 (somente biblioteca padrão).

```
python3 -m unittest discover -s tests -v
```

## Setup da VPS

Ubuntu (aarch64) na Oracle Always Free. O commit do llama.cpp fica em `scripts/versions.env`.
Substitua `$VPS_USER` e `$VPS_HOST`.

```
# 1. no seu computador: enviar os scripts
scp -r scripts $VPS_USER@$VPS_HOST:~/

# 2. na VPS: preparar (pacotes, swap desativado, diretórios) e compilar o llama.cpp
ssh $VPS_USER@$VPS_HOST 'sudo bash scripts/setup-vps.sh && bash scripts/build-llamacpp.sh'

# 3. no seu computador: trazer os --help reais para o repositório
SHA=$(sed -n 's/^LLAMACPP_REF=//p' scripts/versions.env)
mkdir -p docs/llamacpp-help/$SHA
scp $VPS_USER@$VPS_HOST:/opt/llama.cpp/$SHA/help/'*.txt' docs/llamacpp-help/$SHA/

# 4. preencher docs/vps/ambiente.md com a saída real (lscpu, os-release, região,
#    extensões da CPU) e conferir os --help contra a seção "Verificação de flags"
```

Resultado: binários em `/opt/llama.cpp/<commit>/bin/`, symlink `/opt/llama.cpp/current`
e `build-info.json` ao lado, lido por `bench/envinfo.py`. `swapon --show` deve ficar vazio.

## Reproduzir o benchmark

Requer `.env` (copie `.env.example` e preencha `VPS_HOST`/`VPS_USER`) e a VPS já preparada
(seção anterior). O swap precisa estar desligado: o runner aborta se estiver ativo
(`--allow-swap` só para depuração).

```
# 1. no seu computador: sincronizar o código para /srv/gerador/app/
scripts/sync-code.sh

# 2. na VPS: fumaça com o menor modelo (esperado: 4 linhas status=ok, peak_rss_mb preenchido)
ssh $VPS_USER@$VPS_HOST
cd /srv/gerador/app
python3 -m bench.run --grid bench/grid.toml --models-dir /srv/gerador/models \
  --llama-bench /opt/llama.cpp/current/bin/llama-bench \
  --build-info /opt/llama.cpp/current/build-info.json \
  --out-dir /srv/gerador/results --only qwen3.5-2b-q4_0

# 3. grade completa em dois horários (horário de Brasília), ex.: madrugada e meio da tarde,
#    cada um dentro de tmux (mesmo comando, sem --only)
tmux new -s bench
python3 -m bench.run --grid bench/grid.toml --models-dir /srv/gerador/models \
  --llama-bench /opt/llama.cpp/current/bin/llama-bench \
  --build-info /opt/llama.cpp/current/build-info.json \
  --out-dir /srv/gerador/results

# 4. no seu computador: trazer os resultados (backup local em results/)
scripts/pull-results.sh

# 5. copiar docs/benchmark/TEMPLATE-resultados.md para docs/benchmark/AAAA-MM-DD-resultados.md
#    e preencher só com números medidos
```

Saída: `bench-<run_id>.csv` e `env-<run_id>.json` em `/srv/gerador/results`.

## Timer noturno (manter a VPS ativa)

O `setup-vps.sh` instala (sem habilitar) `deploy/systemd/bench-nightly.{service,timer}`, que rodam a grade às
03:00 e 15:00 (America/Sao_Paulo) como carga útil. Detalhes, decisões pendentes (PAYG vs carga
agendada) e o checklist de verificação na VPS (ainda não feita): `docs/ops/keepalive.md`.
Habilite o timer só depois do build do llama.cpp e da primeira execução manual completa (passo 3):

```
sudo systemctl enable --now bench-nightly.timer
systemctl list-timers bench-nightly.timer
```

Uma execução manual concorrente sai com código 3 (mesmo lock `/tmp/gerador-bench.lock`).
