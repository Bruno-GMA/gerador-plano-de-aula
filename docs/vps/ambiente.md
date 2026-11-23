# Ambiente da VPS

Template: as seções marcadas `PENDENTE (preencher na VPS)` dependem de acesso à VPS e
**não foram preenchidas com dados inventados**. Colar apenas saídas reais.

## Região, data e instância

PENDENTE (preencher na VPS)

- Região OCI: ...
- Shape / OCPU / RAM: ...
- Data e hora da coleta (UTC): `date -u`

## lscpu

PENDENTE (preencher na VPS)

Comando: `lscpu`

```
(colar a saída real)
```

## Sistema operacional

PENDENTE (preencher na VPS)

Comandos: `cat /etc/os-release` e `uname -a`

```
(colar a saída real)
```

## Extensões da CPU (fecha a pendência §11 "Confirmar lscpu")

PENDENTE (preencher na VPS)

Comando: `lscpu | grep -o -w -E 'asimddp|i8mm|sve|sve2|bf16|fphp|asimdhp|aes' | sort -u`

| Extensão | Presente? |
|---|---|
| `asimd` (NEON) | PENDENTE |
| `asimddp` (dotprod) | PENDENTE |
| `i8mm` | PENDENTE |
| `sve` | PENDENTE |

## Swap

PENDENTE (preencher na VPS)

Comando: `swapon --show` (deve ser vazio) e `free -m`

## Build do llama.cpp

PENDENTE (preencher na VPS): conteúdo de `/opt/llama.cpp/current/build-info.json`.

Commit fixado em `scripts/versions.env`: `239242322dc24e8c15a458b1beae5064e3358cf8`
(HEAD de master do ggml-org/llama.cpp em 2026-11-23, via `git ls-remote`).

## Verificação de flags (fonte, commit 239242322dc24e8c15a458b1beae5064e3358cf8) — confirmar com --help real na VPS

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

Observação: neste SHA `-lm/--load-mode <auto|none|mmap|mlock|mmap+mlock|dio>` aparece no
README do llama-bench (relevante para a estratégia de memória do §9 do CLAUDE.md).

## Como coletar (na VPS)

```
date -u; lscpu; cat /etc/os-release; uname -a; swapon --show; free -m
cat /opt/llama.cpp/current/build-info.json
```
