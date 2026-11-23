# Setup inicial + Benchmark de viabilidade — Plano de Implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deixar o repositório e a VPS ARM prontos e produzir um benchmark reprodutível (modelo × quantização × threads, em CSV com metadados) que decide se o projeto é viável e qual modelo usar (CLAUDE.md §12, passos 1 e 2).

**Architecture:** Scripts shell idempotentes preparam a VPS e compilam o llama.cpp num commit fixado. Um runner em Python (só stdlib) lê uma grade TOML, baixa/verifica os GGUFs, roda `llama-bench` sob `/usr/bin/time -v` e grava um CSV por execução, anotado com ambiente (lscpu, SO, commit, horário, RSS de pico). Um timer systemd reaproveita o mesmo runner à noite como carga útil anti-ociosidade (§9, opção 2).

**Tech Stack:** Bash, Python ≥ 3.11 (stdlib: `tomllib`, `csv`, `subprocess`, `unittest`), llama.cpp (`llama-bench`), systemd, Ubuntu 24.04 aarch64 (assumido — ver Pré-requisitos).

**Spec:** `CLAUDE.md` (§3, §8, §9, §10, §12)

## Escopo deste plano

Este é o **plano 1 de ~5**. Ficam para planos próprios, depois do resultado do benchmark:
- Plano 2: importação e validação da BNCC (§5).
- Plano 3: pipeline extração → recuperação → geração restrita + logs SQLite (§6, §7).
- Plano 4: front Next.js com streaming e avaliação.
- Plano 5: CI (imagem arm64), Docker Compose, Caddy/HTTPS, autenticação.

## Pré-requisitos (dependem do autor — não bloqueiam as Tasks 1–4)

- VPS A1 criada, acesso SSH com chave, imagem **Ubuntu 24.04 aarch64** (se for Oracle Linux, ajustar só a Task 5: `dnf` no lugar de `apt`).
- Host da VPS em `.env` local (`VPS_HOST`, `VPS_USER`).

## Global Constraints

- Nunca inventar nomes de modelos, flags do llama.cpp ou números de desempenho; verificar no `--help` da versão compilada ou no Hugging Face (§10).
- Quantizações permitidas na grade: `Q4_K_M`, `Q4_0`, `Q5_K_M`, `Q8_0` (§8).
- Threads: `1` e `2` (§8). Métricas: `pp512`, `tg128`, com repetições e aquecimento (§8).
- Swap **desativado** durante benchmarks (§3).
- llama.cpp compilado nativamente com `-DGGML_NATIVE=ON`; commit registrado em todo resultado (§4).
- Registrar `lscpu`, versão do SO, commit do llama.cpp, data e hora em todo resultado (§8).
- Não compilar Next.js na VPS (§3) — não se aplica aqui, mas nada neste plano deve instalar Node na VPS.
- Segredos só em `.env` (nunca commitar); fornecer `.env.example` (§10).
- Python do runner: só stdlib (nada de `pip install` na VPS).
- Commits pequenos e descritivos; README com instruções de reprodução (§10).

## Review Focus

1. **Swap ativo na VPS** → o runner aborta antes de medir, com mensagem clara (teste na Task 4).
2. **GGUF corrompido/baixado pela metade** → sha256 não confere → arquivo removido, erro, nunca é medido (teste na Task 6).
3. **`llama-bench` falha num modelo (OOM, arquivo ruim)** → os resultados dos outros modelos são mantidos, a falha vira linha com `status=error`, exit code final ≠ 0 (teste na Task 4).
4. **Duas execuções simultâneas** (timer noturno + execução manual) → a segunda sai imediatamente sem medir, porque o lock está ocupado (teste na Task 4).
5. **Colunas do CSV do `llama-bench` mudam entre versões** → o merger preserva colunas desconhecidas em vez de depender de uma lista fixa (teste na Task 3).

---

## Estrutura de arquivos

```
.gitignore  .env.example  README.md
bench/
  __init__.py
  grid.py        # carrega grid.toml, valida, monta o comando do llama-bench
  envinfo.py     # lscpu, os-release, swap, loadavg, build-info do llama.cpp
  merge.py       # CSV do llama-bench + RSS de pico + metadados → linhas finais
  download.py    # baixa GGUF do HF e verifica sha256
  run.py         # CLI: preflight, lock, loop da grade, grava resultados
  grid.toml      # grade real (preenchida na Task 6)
tests/
  fixtures/      # lscpu_n1.txt, llama_bench.csv, time_v.txt, proc_swaps_*.txt
  fake_llama_bench.py
  test_grid.py  test_envinfo.py  test_merge.py  test_run.py  test_download.py
scripts/
  versions.env          # LLAMACPP_REF=<commit fixado>
  setup-vps.sh          # pacotes, swap off, diretórios
  build-llamacpp.sh     # clone + cmake nativo + build-info.json + dumps de --help
  pull-results.sh       # rsync results/ da VPS → máquina local (backup fora da VPS)
deploy/systemd/
  bench-nightly.service  bench-nightly.timer
docs/
  llamacpp-help/<commit>/{llama-bench,llama-server}.txt
  benchmark/2026-MM-DD-resultados.md
  ops/keepalive.md
results/                # CSV/JSON de benchmark (commitados: sem dado sensível)
```

Comando de teste em todas as tasks: `python3 -m unittest discover -s tests -v`

---

### Task 1: Repositório + grade de benchmark (`bench/grid.py`)

**Files:**
- Create: `.gitignore`, `.env.example`, `README.md` (esqueleto: objetivo, como rodar os testes), `bench/__init__.py`, `bench/grid.py`, `tests/__init__.py`, `tests/test_grid.py`, `tests/fixtures/grid_ok.toml`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) BenchParams(pp: int, tg: int, repetitions: int, threads: tuple[int, ...])`
  - `@dataclass(frozen=True) ModelSpec(id: str, family: str, quant: str, hf_repo: str, hf_file: str, sha256: str)`
  - `@dataclass(frozen=True) Grid(params: BenchParams, models: tuple[ModelSpec, ...])`
  - `ALLOWED_QUANTS = ("Q4_K_M", "Q4_0", "Q5_K_M", "Q8_0")`
  - `class GridError(ValueError)`
  - `load_grid(path: Path) -> Grid`
  - `build_command(llama_bench: Path, model_path: Path, params: BenchParams) -> list[str]`

Formato do TOML:
```toml
[bench]
pp = 512
tg = 128
repetitions = 5
threads = [1, 2]

[[models]]
id = "exemplo-q4km"
family = "Exemplo"
quant = "Q4_K_M"
hf_repo = "org/repo-GGUF"
hf_file = "modelo-Q4_K_M.gguf"
sha256 = "<64 hex>"
```

- [ ] **Step 1: `git init -b main`; criar `.gitignore`** com `.env`, `models/`, `__pycache__/`, `*.pyc`, `/llama.cpp/`. Criar `.env.example` com `VPS_HOST=`, `VPS_USER=ubuntu`, `HF_TOKEN=` (opcional, comentado).

- [ ] **Step 2: Escrever os testes que falham** em `tests/test_grid.py`:
  - `test_load_grid_ok`: carrega `grid_ok.toml` (1 modelo) → `params == BenchParams(512, 128, 5, (1, 2))`, `models[0].quant == "Q4_K_M"`.
  - `test_rejects_unknown_quant`: `quant = "Q3_K_S"` → `GridError` com `"Q3_K_S"` na mensagem.
  - `test_rejects_duplicate_ids`: dois modelos com mesmo `id` → `GridError`.
  - `test_rejects_bad_sha256`: `sha256 = "abc"` → `GridError`.
  - `test_rejects_bad_threads`: `threads = []` ou `[0]` → `GridError`.
  - `test_build_command`: `build_command(Path("/opt/lb"), Path("/m/x.gguf"), BenchParams(512,128,5,(1,2)))` == `["/opt/lb","-m","/m/x.gguf","-p","512","-n","128","-r","5","-t","1,2","-o","csv"]`.
  (Os testes de TOML inválido escrevem o arquivo em `tempfile.TemporaryDirectory`.)

- [ ] **Step 3: Rodar e ver falhar** — Expected: `ModuleNotFoundError: bench.grid`.

- [ ] **Step 4: Implementar `bench/grid.py`** com `tomllib`. As flags de `build_command` são provisórias: a Task 5 as confere contra o `--help` real e corrige aqui se divergirem.

- [ ] **Step 5: Rodar e ver passar** — Expected: 6 testes OK.

- [ ] **Step 6: Commit** — `git add -A && git commit -m "chore: estrutura inicial do repositório e grade de benchmark"`

---

### Task 2: Coleta de ambiente (`bench/envinfo.py`)

**Files:**
- Create: `bench/envinfo.py`, `tests/test_envinfo.py`, `tests/fixtures/lscpu_n1.txt`, `tests/fixtures/proc_swaps_on.txt`, `tests/fixtures/proc_swaps_off.txt`, `tests/fixtures/build-info.json`

**Interfaces:**
- Produces:
  - `parse_lscpu(text: str) -> dict` → chaves `architecture`, `model_name`, `cpus` (int), `flags` (list[str]; vazia se a linha `Flags:` não existir)
  - `cpu_features(flags: list[str]) -> dict[str, bool]` → chaves exatamente `asimd`, `asimddp`, `i8mm`, `sve`
  - `swap_active(proc_swaps_text: str) -> bool` (true se houver alguma linha além do cabeçalho)
  - `collect_env(build_info_path: Path) -> dict` → `{"timestamp_utc", "hostname", "os_release", "kernel", "lscpu", "cpu_features", "loadavg", "swap_active", "llamacpp": <conteúdo de build-info.json>}`; lê `/proc/swaps`, `/proc/loadavg`, `/etc/os-release`, roda `lscpu`.

- [ ] **Step 1: Criar fixtures.** `lscpu_n1.txt`: saída de lscpu de aarch64 com `Architecture: aarch64`, `CPU(s): 2`, `Model name: Neoverse-N1`, `Flags: fp asimd evtstrm aes pmull sha1 sha2 crc32 atomics fphp asimdhp cpuid asimdrdm lrcpc dcpop asimddp ssbs`. (Fixture sintética para teste; a saída real da VPS será guardada na Task 5.) `proc_swaps_off.txt` só cabeçalho; `_on` com uma linha `/swapfile file 2097148 0 -2`.

- [ ] **Step 2: Testes que falham:**
  - `test_parse_lscpu`: `architecture == "aarch64"`, `cpus == 2`, `"asimddp" in flags`.
  - `test_parse_lscpu_without_flags_line`: texto sem `Flags:` → `flags == []`.
  - `test_cpu_features_n1`: `{"asimd": True, "asimddp": True, "i8mm": False, "sve": False}`.
  - `test_swap_active_on_off`: `_on` → True, `_off` → False, `""` → False.

- [ ] **Step 3: Rodar e ver falhar.**
- [ ] **Step 4: Implementar.** `collect_env` não tem teste unitário (lê o sistema); é exercitado pelo teste de integração da Task 4 com monkeypatch das funções de leitura.
- [ ] **Step 5: Rodar e ver passar.**
- [ ] **Step 6: Commit** — `feat(bench): coleta de lscpu, swap e ambiente`

---

### Task 3: Merge de resultados (`bench/merge.py`)

**Files:**
- Create: `bench/merge.py`, `tests/test_merge.py`, `tests/fixtures/llama_bench.csv`, `tests/fixtures/time_v.txt`

**Interfaces:**
- Produces:
  - `parse_peak_rss_mb(time_v_text: str) -> float | None` — lê `Maximum resident set size (kbytes): N` → `N / 1024`, arredondado a 1 casa; `None` se ausente.
  - `annotate_rows(bench_csv_text: str, extra: dict[str, str]) -> list[dict[str, str]]` — cada linha do CSV do llama-bench + colunas de `extra`; colunas desconhecidas preservadas; em conflito de nome, `extra` recebe prefixo `run_`.
  - `RUN_COLUMNS = ("run_id", "timestamp_utc", "model_id", "family", "quant", "status", "peak_rss_mb", "llamacpp_commit", "os", "cpu_model", "cpu_features", "loadavg_1m")`
  - `append_results(rows: list[dict], path: Path) -> None` — cria com cabeçalho; ao anexar a um arquivo existente com cabeçalho diferente, une as colunas reescrevendo o arquivo (sem perder dados).

- [ ] **Step 1: Fixtures.** `llama_bench.csv`: cabeçalho com `build_commit,model_type,n_threads,n_prompt,n_gen,avg_ts,stddev_ts` e 4 linhas (pp512/tg128 × t=1/2) com números inventados **só para teste**. `time_v.txt`: trecho de `/usr/bin/time -v` com `Maximum resident set size (kbytes): 2621440`.

- [ ] **Step 2: Testes que falham:**
  - `test_peak_rss`: fixture → `2560.0`; texto vazio → `None`.
  - `test_annotate_preserves_unknown_columns`: CSV com coluna extra `foo_novo` → presente em todas as linhas de saída.
  - `test_annotate_adds_extra`: `extra={"model_id": "m1"}` → todas as 4 linhas com `model_id == "m1"`.
  - `test_annotate_conflict_prefix`: CSV já tem `model_id` → extra vira `run_model_id`, original intacto.
  - `test_append_creates_then_appends`: 2 chamadas → 1 cabeçalho, 8 linhas.
  - `test_append_unions_columns`: 2ª chamada com coluna nova → arquivo final tem a coluna; linhas antigas ficam com `""`.

- [ ] **Step 3: Rodar e ver falhar.** · **Step 4: Implementar** (`csv.DictReader/DictWriter`). · **Step 5: Rodar e ver passar.**
- [ ] **Step 6: Commit** — `feat(bench): merge do CSV do llama-bench com metadados e RSS`

---

### Task 4: Runner (`bench/run.py`)

**Files:**
- Create: `bench/run.py`, `tests/fake_llama_bench.py`, `tests/test_run.py`

**Interfaces:**
- Consumes: `load_grid`, `build_command` (Task 1); `collect_env`, `swap_active` (Task 2); `annotate_rows`, `parse_peak_rss_mb`, `append_results` (Task 3); `ensure_model` (Task 6 — até lá, `run.py` aceita `--skip-download` e espera o arquivo em `models_dir/<hf_file>`).
- Produces: CLI
  ```
  python3 -m bench.run --grid bench/grid.toml --models-dir models \
      --llama-bench /opt/llama.cpp/current/bin/llama-bench \
      --build-info /opt/llama.cpp/current/build-info.json \
      --out-dir results [--only <model_id>...] [--skip-download] [--allow-swap] [--lock-file /tmp/bench.lock]
  ```
  Saídas: `results/bench-<run_id>.csv` e `results/env-<run_id>.json`, `run_id = YYYYmmddTHHMMSSZ` (UTC). Exit 0 se todos os modelos ok; 1 se algum falhou; 2 se abortou no preflight; 3 se o lock estava ocupado.
  `main(argv: list[str]) -> int`.

Algoritmo:
1. Lock não bloqueante (`fcntl.flock(LOCK_EX | LOCK_NB)`); ocupado → stderr `"outra execução em andamento"`, exit 3.
2. `env = collect_env(...)`; se `env["swap_active"]` e não `--allow-swap` → stderr `"swap ativo: desative com 'sudo swapoff -a'"`, exit 2. Grava `env-<run_id>.json`.
3. Para cada modelo: roda `["/usr/bin/time", "-v", *build_command(...)]`, stdout = CSV, stderr capturado. Se exit ≠ 0 → uma linha com `status=error` e `error_tail` (últimas 20 linhas do stderr). Se ok → `annotate_rows` com `status=ok` e `peak_rss_mb`. `append_results` **após cada modelo** (falha posterior não apaga o que já foi medido).

- [ ] **Step 1: `tests/fake_llama_bench.py`** — executável que imprime `tests/fixtures/llama_bench.csv`; se o caminho do `-m` contém `"boom"`, escreve no stderr e sai com 1. Os testes passam `--llama-bench` apontando para ele e fazem patch de `/usr/bin/time` por uma variável de módulo `TIME_CMD` (no teste, `[]`; em produção, `["/usr/bin/time", "-v"]`).

- [ ] **Step 2: Testes que falham** (`tests/test_run.py`, com `collect_env` substituído por stub que devolve `swap_active` controlável):
  - `test_happy_path`: 2 modelos → exit 0; CSV com 8 linhas, todas `status=ok`; `env-*.json` existe.
  - `test_aborts_when_swap_active`: stub com swap ativo → exit 2; nenhum `bench-*.csv` criado.
  - `test_allow_swap_flag`: mesmo cenário + `--allow-swap` → exit 0.
  - `test_failure_keeps_other_results`: modelos `[ok1, boom, ok2]` → exit 1; 8 linhas `ok` + 1 linha `error` com `error_tail` não vazio.
  - `test_lock_busy`: teste segura o lock antes → exit 3, nada gravado.
  - `test_only_filter`: `--only ok2` → só linhas de `ok2`.

- [ ] **Step 3: Rodar e ver falhar.** · **Step 4: Implementar.** · **Step 5: Rodar e ver passar** (todos os testes do projeto).
- [ ] **Step 6: Commit** — `feat(bench): runner com preflight de swap, lock e tolerância a falhas`

---

### Task 5: Setup da VPS + build do llama.cpp

**Files:**
- Create: `scripts/versions.env`, `scripts/setup-vps.sh`, `scripts/build-llamacpp.sh`, `docs/llamacpp-help/<commit>/llama-bench.txt`, `docs/llamacpp-help/<commit>/llama-server.txt`, `docs/vps/ambiente.md`
- Modify: `bench/grid.py` (só se as flags divergirem do `--help`), `README.md`

**Interfaces:**
- Produces: `/opt/llama.cpp/<commit>/bin/{llama-bench,llama-server,llama-cli}`, symlink `/opt/llama.cpp/current`, e `/opt/llama.cpp/<commit>/build-info.json` = `{"commit": str, "describe": str, "built_at_utc": str, "cmake_flags": [str], "compiler": str}`. Consumido por `collect_env` (Task 2).

- [ ] **Step 1: `scripts/versions.env`** — `LLAMACPP_REF=<SHA do HEAD de master do ggml-org/llama.cpp no dia>`. Obter com `git ls-remote https://github.com/ggml-org/llama.cpp HEAD`. SHA completo, nunca branch.

- [ ] **Step 2: `scripts/setup-vps.sh`** (idempotente, `set -euo pipefail`, roda com sudo): `apt-get install -y build-essential cmake git curl time python3 rsync`; `swapoff -a` e comentar linhas `swap` do `/etc/fstab` (backup em `/etc/fstab.bak-<data>`); remover `/swapfile` se existir; criar `/opt/llama.cpp` e `/srv/gerador/{models,results}` com dono `$SUDO_USER`; checar `python3 -c 'import tomllib'`. Imprimir no final `lscpu`, `cat /etc/os-release`, `swapon --show` (deve ser vazio).

- [ ] **Step 3: `scripts/build-llamacpp.sh`**: lê `versions.env`; clone em `/opt/llama.cpp/src` (ou fetch), `git checkout $LLAMACPP_REF`; `cmake -B build -DGGML_NATIVE=ON -DCMAKE_BUILD_TYPE=Release`; `cmake --build build -j 2 --target llama-bench llama-server llama-cli`; copiar binários para `/opt/llama.cpp/$LLAMACPP_REF/bin`; gravar `build-info.json`; `ln -sfn` para `current`; salvar `llama-bench --help` e `llama-server --help` em `/opt/llama.cpp/$LLAMACPP_REF/help/`.

- [ ] **Step 4: Verificar localmente** — `shellcheck scripts/*.sh` (instalar se faltar) → Expected: sem avisos.

- [ ] **Step 5: Rodar na VPS** — `scp -r scripts $VPS_USER@$VPS_HOST:~/ && ssh ... 'sudo bash scripts/setup-vps.sh && bash scripts/build-llamacpp.sh'`. Expected: `swapon --show` vazio; `/opt/llama.cpp/current/bin/llama-bench --help` roda.

- [ ] **Step 6: Trazer evidências para o repo** — copiar os `--help` para `docs/llamacpp-help/<commit>/`; escrever `docs/vps/ambiente.md` com a saída **real** de `lscpu`, `/etc/os-release`, região da VPS, data e se `asimddp`/`i8mm`/`sve` estão presentes (fecha a pendência §11 "Confirmar lscpu").

- [ ] **Step 7: Conferir flags** — confirmar no `llama-bench.txt` que `-m`, `-p`, `-n`, `-r`, `-t` (com lista separada por vírgula) e `-o csv` existem, e como funciona o aquecimento (warmup padrão ou flag). Se algo divergir, corrigir `build_command` + `test_build_command` e rodar os testes. Registrar a conclusão em `docs/vps/ambiente.md`.

- [ ] **Step 8: Commit** — `feat(vps): setup idempotente e build nativo do llama.cpp em commit fixado`

---

### Task 6: Seleção e download dos modelos (`bench/download.py` + `grid.toml`)

**Files:**
- Create: `bench/download.py`, `tests/test_download.py`, `bench/grid.toml`
- Modify: `bench/run.py` (chamar `ensure_model` quando não houver `--skip-download`)

**Interfaces:**
- Produces:
  - `class ChecksumError(RuntimeError)`
  - `hf_url(spec: ModelSpec) -> str` → `https://huggingface.co/{hf_repo}/resolve/main/{hf_file}`
  - `ensure_model(spec: ModelSpec, models_dir: Path, fetch: Callable[[str, Path], None] = _urllib_fetch) -> Path` — se o arquivo existe e o sha confere, não baixa; baixa para `<arquivo>.part`, verifica sha256 em streaming, renomeia; sha errado → apaga `.part` e levanta `ChecksumError`. Usa `HF_TOKEN` do ambiente se definido.

- [ ] **Step 1: Testes que falham** (`fetch` falso que escreve bytes conhecidos):
  - `test_hf_url`: monta a URL exata.
  - `test_downloads_and_verifies`: sha correto → arquivo final existe, sem `.part`.
  - `test_checksum_mismatch_removes_partial`: sha errado → `ChecksumError`; nem final nem `.part` existem.
  - `test_skips_existing_valid_file`: arquivo já presente e válido → `fetch` não é chamado.
  - `test_redownloads_existing_corrupt_file`: arquivo presente com sha errado → `fetch` chamado uma vez.

- [ ] **Step 2: Rodar e ver falhar.** · **Step 3: Implementar.** · **Step 4: Rodar e ver passar.**

- [ ] **Step 5: Pesquisar os modelos no Hugging Face (sem inventar).** Para as famílias **Qwen3.5** (menores, ex.: ~2B e ~4B) e **Tucano 2** (0,5B–3,7B): confirmar nomes exatos, licença, existência de GGUF oficial ou de terceiro confiável e o sha256 de cada arquivo (página "Files" → LFS, ou API `https://huggingface.co/api/models/<repo>/tree/main`). Se não houver GGUF numa das quantizações da grade, **não** substituir por outra; registrar a lacuna. Converter com `convert_hf_to_gguf.py` + `llama-quantize` fica como decisão do autor (fazer na máquina local, não na VPS).

- [ ] **Step 6: Preencher `bench/grid.toml`** com 1 entrada por (modelo, quantização) encontrada; `id` no formato `<familia>-<tamanho>-<quant>` em minúsculas. Somar os tamanhos dos arquivos e confirmar que o maior cabe com folga em 12 GB de RAM; anotar no topo do arquivo, em comentário, a data da pesquisa e os links.

- [ ] **Step 7: Testar** `load_grid("bench/grid.toml")` sem erro: `python3 -c "from bench.grid import load_grid; print(len(load_grid(__import__('pathlib').Path('bench/grid.toml')).models))"`.

- [ ] **Step 8: Commit** — `feat(bench): download com sha256 e grade de modelos verificada no HF`

---

### Task 7: Primeira rodada na VPS + relatório de viabilidade

**Files:**
- Create: `scripts/pull-results.sh`, `results/bench-*.csv`, `results/env-*.json`, `docs/benchmark/2026-MM-DD-resultados.md`
- Modify: `README.md` (seção "Reproduzir o benchmark")

- [ ] **Step 1: `scripts/pull-results.sh`** — lê `.env`, `rsync -av $VPS_USER@$VPS_HOST:/srv/gerador/results/ results/`. É também o backup fora da VPS.

- [ ] **Step 2: Sincronizar o código e rodar um modelo só** (fumaça): `rsync bench/ → VPS`, depois `python3 -m bench.run ... --only <menor modelo>`. Expected: exit 0, CSV com 4 linhas `status=ok`, `peak_rss_mb` preenchido, `build_commit` igual a `LLAMACPP_REF`.

- [ ] **Step 3: Rodar a grade completa em dois horários diferentes** (ex.: madrugada e meio da tarde, horário de Brasília), cada um num `tmux`. Expected: exit 0 ou 1 (com falhas explicadas pelo `error_tail`).

- [ ] **Step 4: `pull-results.sh`** e conferir que os CSVs chegaram.

- [ ] **Step 5: Escrever `docs/benchmark/...-resultados.md`** só com números medidos: tabela (modelo, quant, t, pp512 t/s, tg128 t/s ± desvio, RSS de pico), diferença entre horários, e a estimativa de tempo de um plano de 600–900 tokens = `prompt_tokens/pp + tokens/tg` para cada combinação. Conclusão: viável ou não; modelo + quant + threads escolhidos; proposta de meta de TTFT e de tempo total (§8: definir **depois** de medir).

- [ ] **Step 6: Commit** — `docs(bench): resultados da primeira rodada e decisão de viabilidade`

---

### Task 8: Manter a VPS ativa (timer noturno + runbook)

**Files:**
- Create: `deploy/systemd/bench-nightly.service`, `deploy/systemd/bench-nightly.timer`, `docs/ops/keepalive.md`
- Modify: `scripts/setup-vps.sh` (instalar/habilitar o timer), `README.md`

**Interfaces:**
- Consumes: CLI de `bench.run` (Task 4), com o mesmo `--lock-file` usado nas execuções manuais.

- [ ] **Step 1: Unidades systemd.** Service `Type=oneshot`, `User=<usuário da VPS>`, `WorkingDirectory=/srv/gerador/app`, `ExecStart=/usr/bin/python3 -m bench.run --grid bench/grid.toml --models-dir /srv/gerador/models --llama-bench /opt/llama.cpp/current/bin/llama-bench --build-info /opt/llama.cpp/current/build-info.json --out-dir /srv/gerador/results --lock-file /srv/gerador/bench.lock` (o mesmo caminho nas execuções manuais; o diretório já pertence ao usuário pelo `setup-vps.sh`). Timer: `OnCalendar=*-*-* 03,15:00 America/Sao_Paulo`, `Persistent=true`. Os dois horários alimentam a análise de variância entre horários (§8).

- [ ] **Step 2: Verificar** — `systemd-analyze verify deploy/systemd/bench-nightly.*` → sem erros. Na VPS, depois do setup: `systemctl list-timers bench-nightly.timer` mostra a próxima execução.

- [ ] **Step 3: Disparo manual** — `sudo systemctl start bench-nightly.service`; durante a execução, rodar `python3 -m bench.run ...` manualmente → Expected: exit 3 (lock). Depois, conferir que um novo `bench-*.csv` apareceu.

- [ ] **Step 4: `docs/ops/keepalive.md`** — checklist das decisões do autor (§9), sem afirmar o que não foi verificado:
  - [ ] Ler https://docs.oracle.com/iaas/Content/FreeTier/resourceref.htm e anotar o limite atual e a data da leitura.
  - [ ] Decidir: Pay As You Go (com budget e alerta em R$ 0,01) **ou** só a carga agendada.
  - [ ] Criar alarme no OCI Monitoring (CPU e memória baixas) com aviso por e-mail.
  - [ ] Medir no console da OCI quanto a utilização sobe nas noites do timer (anotar aqui).
  - [ ] Backup: rodar `scripts/pull-results.sh` semanalmente (ou cron local).
  - [ ] `llama-server` residente com `--mlock`/`--no-mmap`: fica para o Plano 3 (conferir as flags no `docs/llamacpp-help/`).

- [ ] **Step 5: Commit** — `feat(ops): timer noturno de benchmark como carga útil e runbook anti-ociosidade`
