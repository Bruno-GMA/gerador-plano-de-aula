# Ambiente da VPS

Saídas reais coletadas na VPS em Thu Nov 26 14:18:38 UTC 2026 (comando no fim do arquivo). Nada aqui foi inventado.

## Região, data e instância

- Região OCI: `sa-saopaulo-1` (metadados da instância, `http://169.254.169.254/opc/v2/instance/`)
- Shape: `VM.Standard.A1.Flex`, 2 OCPU, 12 GB de RAM, 2 Gbps de rede
- Hostname: `instance-20261119-1535`
- Data e hora da coleta (UTC): `Thu Nov 26 14:18:38 UTC 2026`

## lscpu

(linhas `Vulnerability` omitidas)

```
Architecture:                            aarch64
CPU op-mode(s):                          32-bit, 64-bit
Byte Order:                              Little Endian
CPU(s):                                  2
On-line CPU(s) list:                     0,1
Vendor ID:                               ARM
Model name:                              Neoverse-N1
Model:                                   1
Thread(s) per core:                      1
Core(s) per socket:                      2
Socket(s):                               1
Stepping:                                r3p1
BogoMIPS:                                50.00
Flags:                                   fp asimd evtstrm aes pmull sha1 sha2 crc32 atomics fphp asimdhp cpuid asimdrdm lrcpc dcpop asimddp
NUMA node(s):                            1
NUMA node0 CPU(s):                       0,1
```

## Sistema operacional

```
PRETTY_NAME="Ubuntu 26.04.1 LTS"
NAME="Ubuntu"
VERSION_ID="26.04"
VERSION="26.04.1 LTS (Resolute Raccoon)"
VERSION_CODENAME=resolute
ID=ubuntu
ID_LIKE=debian
HOME_URL="https://www.ubuntu.com/"
SUPPORT_URL="https://help.ubuntu.com/"
BUG_REPORT_URL="https://bugs.launchpad.net/ubuntu/"
PRIVACY_POLICY_URL="https://www.ubuntu.com/legal/terms-and-policies/privacy-policy"
UBUNTU_CODENAME=resolute
LOGO=ubuntu-logo
Linux instance-20261119-1535 7.0.0-1015-oracle #16-Ubuntu SMP PREEMPT Mon Oct 19 19:44:58 UTC 2026 aarch64 GNU/Linux
```

## Extensões da CPU (fecha a pendência §11 "Confirmar lscpu")

Comando: `lscpu | grep -o -w -E 'asimd|asimddp|i8mm|sve|sve2|bf16|fphp|asimdhp|aes' | sort -u` → `aes asimd asimddp asimdhp fphp`

| Extensão | Presente? |
|---|---|
| `asimd` (NEON) | sim |
| `asimddp` (dotprod) | sim |
| `i8mm` | não |
| `sve` | não |
| `bf16` | não |

Confirma o previsto no CLAUDE.md §3: Neoverse-N1 (r3p1) com NEON + dotprod, sem i8mm/SVE.

## Swap

`swapon --show` vazio (swap desligado). `free -m`:

```
total        used        free      shared  buff/cache   available
Mem:           11924         961        3368           5        7821       10963
Swap:              0           0           0
```

## Build do llama.cpp

`/opt/llama.cpp/current/build-info.json`:

```json
{
  "commit": "239242322dc24e8c15a458b1beae5064e3358cf8",
  "describe": "b12653-17-g239242322",
  "built_at_utc": "2026-11-23T20:14:36Z",
  "cmake_flags": [
    "-DGGML_NATIVE=ON",
    "-DCMAKE_BUILD_TYPE=Release",
    "-DBUILD_SHARED_LIBS=OFF"
  ],
  "compiler": "cc (Ubuntu 15.2.0-16ubuntu1) 15.2.0"
}
```

Commit fixado em `scripts/versions.env`: `239242322dc24e8c15a458b1beae5064e3358cf8`
(HEAD de master do ggml-org/llama.cpp em 2026-11-23, via `git ls-remote`).

## Verificação de flags (fonte, commit 239242322dc24e8c15a458b1beae5064e3358cf8) — confirmada com o --help real

Feita lendo o código-fonte nesse SHA (checkout em diretório temporário, nada compilado
nem executado). **Não substitui** o `--help` do binário compilado na VPS: conferir os
dumps em `docs/llamacpp-help/239242322dc24e8c15a458b1beae5064e3358cf8/`.

Arquivos: `tools/llama-bench/llama-bench.cpp` e `tools/llama-bench/README.md`.

| Flag usada em `build_command` | Evidência no SHA | Resultado |
|---|---|---|
| `-m <arquivo>` | `llama-bench.cpp:563` (`-m` / `--model`) | existe |
| `-p 512` | `llama-bench.cpp:592` (`-p` / `--n-prompt`; padrão 512) | existe |
| `-n 128` | `llama-bench.cpp:599` (`-n` / `--n-gen`; padrão 128) | existe |
| `-r 5` | `llama-bench.cpp:1026` (`-r` / `--repetitions`; padrão 5, README linha 28) | existe |
| `-t 1,2` | `llama-bench.cpp:699` usa `parse_int_range` (linha 293), regex aceita lista separada por vírgula (`(?:,\|$)`), também faixas `a-b` | lista por vírgula suportada |
| `-o csv` | `llama-bench.cpp:1044` (`-o` / `--output`; aceita `csv\|json\|jsonl\|md\|sql`, padrão `md`) | existe |

Aquecimento (warmup): **ligado por padrão**. `llama-bench.cpp:2434-2456` executa um
warmup de prompt e de geração antes de medir, a menos que `--no-warmup` seja passado
(`llama-bench.cpp:1060`, `no_warmup` padrão `false`, linha 422). `build_command` não passa
`--no-warmup`, então o warmup ocorre. Há também `--delay <s>` entre testes (padrão 0).

CSV (README, seção CSV): colunas incluem `build_commit`, `build_number`, `cpu_info`,
`n_threads`, `n_prompt`, `n_gen`, `avg_ns`, `stddev_ns`, `avg_ts`, `stddev_ts`.
Com `-t 1,2` espera-se uma linha por combinação (teste pp e tg × threads).

Alvos CMake no SHA: `tools/llama-bench/CMakeLists.txt:17` (`llama-bench`),
`tools/server/CMakeLists.txt:72` (`llama-server`), `tools/cli/CMakeLists.txt:19`
(`llama-cli`). Todos existem.

Conclusão: nenhuma divergência; `bench/grid.py::build_command` não precisou mudar.

**Confirmado em 2026-11-26 com o `--help` do binário compilado na VPS** (`docs/llamacpp-help/239242322dc24e8c15a458b1beae5064e3358cf8/llama-bench.txt`): `-m`, `-p` (padrão 512), `-n` (padrão 128), `-r` (padrão 5), `-t`, `-o csv|json|jsonl|md|sql` e `--no-warmup` existem.

Observação: neste SHA `-lm/--load-mode <auto|none|mmap|mlock|mmap+mlock|dio>` aparece no
README do llama-bench (relevante para a estratégia de memória do §9 do CLAUDE.md).

## Como coletar (na VPS)

```
date -u; lscpu; cat /etc/os-release; uname -a; swapon --show; free -m
cat /opt/llama.cpp/current/build-info.json
```
