# Design: pipeline de geração com logs

Data: 2026-12-02. Status: rascunho para aprovação do autor (revisado após a checagem de quem vai construir). Implementa o passo 4 do §12 do CLAUDE.md (pipeline §6 com
logs §7), com a extração por SLM (§6.1) fora por enquanto.

## Intenção

Ligar as peças que já existem numa geração completa e **registrada**: do texto livre da professora, da turma e da etapa
(ou período) até o plano final, gravando uma linha de log por geração com tudo o que a fase 2 vai analisar (tempo,
qualidade, custo, pertinência das habilidades). Os logs são o dado da pesquisa: uma geração que não foi registrada não
existe para a fase 2.

## Abordagens consideradas

1. **(Escolhida pelo autor) Python, como biblioteca e linha de comando, rodando na VPS ao lado do `llama-server`.**
   Reaproveita o que já existe (modelos de plano, prompt, checagem e corte, recuperação), grava logs reais já agora e
   lê o pico de memória do `llama-server` pelo `/proc` do host. A ponte com o Next.js (portar para TypeScript ou um
   serviço fino) fica para o passo do front-end. O formato do log é o mesmo em qualquer linguagem.
2. TypeScript direto no Next.js: um runtime só no Easypanel, mas reescreve recuperação e corte (duas versões a manter),
   monta o app antes de existir log e não enxerga o `/proc` do host (perde o pico de memória por geração).
3. Python como serviço HTTP com o Next.js só de tela: reaproveita tudo, mas é um serviço a mais e contraria o §4
   ("sem FastAPI na fase 1").

## Objetivos, não objetivos, antiobjetivos

- Objetivo: `gerar` de ponta a ponta + tabela de log com os campos do §7 + exportação para CSV com um comando +
  registro da avaliação da professora (usável, dificuldade = esforço de uso 1–5, comentário).
- Não objetivo: extração por SLM; API HTTP; interface; parse incremental do JSON para pintar a tabela linha a linha
  (vai com o front); subir o `llama-server` como serviço (passo 6); mudar o prompt ou os modelos de plano.
- Antiobjetivo: texto do prompt ou do plano em logs de aplicação fora da tabela (§7); o modelo escrever a descrição de
  uma habilidade; medir tempos durante o benchmark noturno sem marcar isso no log.

## Onde roda e o que conta como dado

- **Só as gerações feitas na VPS contam para a fase 2.** Tempo, carga, lock do benchmark e memória são lidos da máquina
  que roda o cliente; com cliente e `llama-server` no mesmo host, essas medidas valem. Toda linha grava `host`
  (hostname de quem gerou); no computador do autor o banco de logs é só de desenvolvimento.
- **A BNCC é importada na própria VPS** a partir do arquivo fixado (commit `7f70ff1de33c4a1cc2ed18604a45fa5c4678494f`,
  hash do blob conferido), por um script; o importador grava a versão do dataset numa tabela `meta` do banco, e cada
  linha de log guarda `bncc_versao`.
- **Backup fora da VPS (§9):** `scripts/pull-logs.sh`, no mesmo molde do `pull-results.sh`, traz o banco de logs para o
  computador do autor.

## Fluxo de uma geração

1. **Entradas:** modelo de plano (nome do arquivo em `schemas/` sem `.schema.json`, ex.: `plano-semanal-penedo`), turma, etapa ou período (conforme `x-template.entradas`), texto
   livre não vazio. Entrada inválida: erro, sem chamar o modelo e **sem** linha de log (não é uma geração).
2. **Recuperação:** `Indice.desde_db(bncc).candidatas(texto, turma, k)` com `k` = 8. `SemCandidatas`: grava linha de log
   com `status = "sem_candidatas"` e não chama o modelo (a taxa disso é dado da fase 2).
3. **Prompt e schema:** `build_messages` e `request_schema` existentes (mesmo prompt do `plano.smoke`).
4. **Chamada ao `llama-server` em streaming** (`/v1/chat/completions`, `stream: true`, `temperature: 0`,
   `response_format` com o JSON Schema). Medidas no cliente: `ttft_ms` = do envio ao primeiro trecho com conteúdo;
   `total_ms` = do envio ao fim. `prompt_tokens`, `gen_tokens` e `tokens_per_s` vêm de `usage`/`timings` se o último
   trecho do stream os trouxer (**verificar na VPS**; a doc mostra `timings` na resposta, não confirma no stream); se
   não vierem, ficam nulos, sem estimativa.
5. **Processo do `llama-server`:** o pid é encontrado sozinho (único processo com nome `llama-server` em `/proc`;
   `--llama-pid` só se houver mais de um). Da linha de comando dele (`/proc/<pid>/cmdline`) saem `threads` (`-t`) e
   `thinking` (`--reasoning-budget 0` = desligado), que dependem de como o servidor subiu. Uma thread lê `VmRSS` de
   `/proc/<pid>/status` a cada ~100 ms durante a chamada; `peak_rss_mb` = o maior valor. Sem pid ou sem acesso: nulos.
6. **Checagem e corte:** `check_output` existente (códigos válidos, até 3, teto da gramática, `no_teto`, `aparados`,
   `output_final`). Saída inválida (JSON quebrado, código fora, texto acima do teto): `status = "saida_invalida"`.
7. **Plano final:** `output_final` + as habilidades escolhidas com a **descrição oficial do banco**.
8. **Log:** uma linha por geração que chegou à recuperação, inclusive as que falharam; falha de rede/servidor:
   `status = "erro_servidor"` com a mensagem.

## Tabela de log `geracao` (SQLite)

Arquivo separado do banco da BNCC: `data/logs.sqlite` no computador, `/srv/gerador/data/logs.sqlite` na VPS.

| Coluna | Conteúdo |
|---|---|
| `id`, `timestamp_utc` | identificação |
| `status`, `erro` | `ok`, `sem_candidatas`, `saida_invalida`, `erro_servidor`; mensagem |
| `input_text`, `template_id`, `turma`, `etapa`, `periodo` | entrada; `template_id` = `x-template.id`, com versão (ex.: `plano-semanal-penedo/v1`) |
| `extracted_params` | nulo enquanto a extração estiver fora (coluna mantida do §7) |
| `candidate_codes` | JSON `[{codigo, score}]` na ordem do ranking |
| `chosen_codes`, `raw_codes` | JSON: depois de `clean_codes` e como o modelo devolveu |
| `model`, `quantization` | do nome do arquivo em `GET /props` → `model_path` (ex.: `Qwen3.5-2B-Q4_0.gguf` → `Qwen3.5-2B` e `Q4_0`), a mesma convenção da grade do benchmark |
| `llamacpp_commit` | `commit` de `/opt/llama.cpp/current/build-info.json` (a mesma fonte do benchmark, para cruzar os dados); sem o arquivo, o `build_info` do `/props` |
| `ctx_size` | `GET /props` → `default_generation_settings.n_ctx` |
| `threads`, `thinking` | da linha de comando do processo do `llama-server` (passo 5) |
| `host`, `bncc_versao` | hostname de quem gerou; versão do dataset gravada na tabela `meta` do banco da BNCC |
| `prompt_tokens`, `gen_tokens`, `ttft_ms`, `tokens_per_s`, `total_ms`, `peak_rss_mb` | métricas (passos 4 e 5) |
| `output_json`, `output_final_json` | texto bruto do modelo; plano depois do corte |
| `field_lengths`, `aparados`, `no_teto` | JSON (§7 e plano semanal) |
| `usable`, `difficulty`, `comment` | avaliação da professora, nulos até ser registrada |
| `loadavg_1m`, `bench_em_execucao`, `app_commit` | contexto: carga da VPS, se o lock do benchmark estava ocupado, versão do código |

`app_commit`: o `scripts/sync-code.sh` grava o commit local em `/srv/gerador/app/VERSION` (a VPS não tem `.git`).

## Linhas de comando

- `python3 -m plano.gerar --template <nome> --turma ... (--etapa ... | --periodo ...) --texto ...` com `--url`,
  `--bncc-db`, `--logs-db`, `-k` e `--llama-pid` opcionais. Imprime o plano final (rótulo e
  texto de cada campo; habilidades com código e descrição oficial) e o `id` do log. Saída: 0 ok; 1 sem candidatas ou
  saída inválida; 2 entrada inválida; 3 servidor ou banco inacessível.
- `python3 -m plano.logs exportar --db ... --saida arquivo.csv`: todas as colunas, JSON como texto.
- `python3 -m plano.logs avaliar --db ... --id N --usavel sim|nao --dificuldade 1-5 [--comentario ...]`: até existir a
  tela, o autor registra o retorno da professora. Grava por cima de uma avaliação anterior da mesma linha.

## Minhas decisões (para o autor conferir)

- Falha de entrada não gera linha de log; falha depois da recuperação gera (com `status`).
- Banco de logs separado do banco da BNCC (o da BNCC é recriado a cada importação).
- `thinking` = desligado por padrão (o servidor sobe com `--reasoning-budget 0`); a medição com thinking ligado vem
  depois (§6.5).
- Colunas além do §7: `status`, `erro`, `raw_codes`, `output_final_json`, `aparados`, `no_teto`, `periodo`,
  `loadavg_1m`, `bench_em_execucao`, `app_commit`, `host`, `bncc_versao`.
- Só gerações na VPS contam como dado; o banco local é de desenvolvimento (a coluna `host` separa).
- `threads` e `thinking` lidos do processo do servidor, não declarados (um valor declarado pode mentir).
- Commit do llama.cpp do `build-info.json`, igual ao benchmark; quantização pelo nome do arquivo.
- BNCC reimportada na VPS a partir do arquivo fixado; backup dos logs por `scripts/pull-logs.sh`.
- O `plano.smoke` continua como está (teste rápido sem log).

## Deixado para quem implementar

- Divisão em módulos e como testar o streaming sem o modelo (servidor falso em `http.server` ou cliente injetável).
- Formato exato da impressão do plano no terminal.
- Verificação na VPS, com o `llama-server` de pé fora das janelas do benchmark, de quais campos o stream traz.
