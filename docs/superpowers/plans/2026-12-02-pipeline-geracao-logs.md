# Pipeline de geração com logs — Plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `python3 -m plano.gerar` gera um plano de ponta a ponta na VPS e grava uma linha de log por geração (§7), com exportação para CSV, registro da avaliação e backup fora da VPS.

**Architecture:** Módulos pequenos em `plano/`: `logs.py` (tabela e CLI de exportar/avaliar), `processo.py` (pid, linha de comando e memória do `llama-server` via `/proc`), `llama.py` (cliente em streaming e `/props`), `pipeline.py` (orquestração) e `gerar.py` (CLI). Tudo com dependências injetáveis para testar sem modelo: `/proc` falso em diretório temporário e um `llama-server` falso em `http.server`.

**Tech Stack:** Python ≥ 3.11 (somente stdlib, `unittest`), SQLite, `llama-server` (commit `239242322dc24e8c15a458b1beae5064e3358cf8`).

**Spec:** `docs/superpowers/specs/2026-12-02-pipeline-geracao-logs-design.md`

## Global Constraints

- Só biblioteca padrão. Sem extração por SLM. Sem API HTTP própria.
- `status` ∈ {`ok`, `sem_candidatas`, `saida_invalida`, `erro_servidor`}. Entrada inválida não grava linha.
- Saída do `plano.gerar`: 0 ok; 1 `sem_candidatas` ou `saida_invalida`; 2 entrada inválida; 3 `erro_servidor` ou banco inacessível.
- Medidas sem estimativa: o que o servidor não informar fica nulo.
- Descrições das habilidades sempre do banco; texto do prompt e do plano nunca em log de aplicação (stdout do CLI é a saída pedida, não log).
- Colunas da tabela `geracao`, nesta ordem: `id, timestamp_utc, status, erro, host, app_commit, template_id, turma, etapa, periodo, input_text, extracted_params, candidate_codes, raw_codes, chosen_codes, model, quantization, llamacpp_commit, threads, ctx_size, thinking, bncc_versao, prompt_tokens, gen_tokens, ttft_ms, tokens_per_s, total_ms, peak_rss_mb, loadavg_1m, bench_em_execucao, output_json, output_final_json, field_lengths, aparados, no_teto, usable, difficulty, comment`.
- Não usar flags do `llama-server` além das já conferidas no `--help` (`-m`, `-t`, `-c`, `-np`, `--host`, `--port`, `--reasoning-budget`); não mandar campos de requisição não documentados (sem `stream_options`).
- Não rodar o `llama-server` na VPS entre 03:00–04:40 e 15:00–16:40 (Brasília) nem com `/tmp/gerador-bench.lock` ocupado.
- Commits pequenos, **sem** `Co-Authored-By` nem rodapé de IA (regra do autor). Testes: `python3 -m unittest discover -s tests`.

## Review Focus

- Stream que termina sem `timings`/`usage` → métricas de tokens nulas, nunca erro nem estimativa. (Task 4)
- Mais de um processo `llama-server` sem `--llama-pid` → erro claro; nenhum → campos do processo nulos, geração segue. (Task 3)
- `difficulty` fora de 1–5, `id` inexistente ou `usable` inválido no `avaliar` → erro, nada gravado. (Task 2)
- Servidor fora do ar no meio da geração → linha com `erro_servidor` e saída 3, sem traceback. (Task 5)
- Banco de logs em diretório que não existe ainda → criado; banco da BNCC ausente → saída 3 sem linha. (Tasks 2 e 5)

---

### Task 1: Versão do dataset no banco da BNCC

**Files:** Modify `plano/bncc.py`; Test `tests/test_bncc_import.py`

**Interfaces:**
- Produces: `blob_sha1(caminho: Path) -> str` (o hash de blob do git: `sha1(b"blob %d\0" % tamanho + conteúdo)`); `build_db(json_path, db_path, versao: str | None = None) -> int` também recria a tabela `meta(chave TEXT PRIMARY KEY, valor TEXT)` com `json_blob_sha1` e, se dado, `versao`; `ler_versao(db_path: Path) -> str | None` devolve `versao` se houver, senão os 12 primeiros caracteres de `json_blob_sha1`, senão `None` (banco antigo sem `meta`). CLI ganha `--versao`.

- [ ] **Step 1: Testes que falham:** `test_blob_sha1_igual_ao_git` (arquivo com `b"abc\n"` → `"8baef1b4abc478178b004d62031cf7fe6db6f903"`); `test_meta_com_versao` (`build_db(..., versao="dados-2026.08")` → `ler_versao == "dados-2026.08"`); `test_meta_sem_versao_usa_hash` (`ler_versao` tem 12 caracteres hexadecimais); `test_banco_sem_meta` (banco só com a tabela `habilidade` → `ler_versao` é `None`).
- [ ] **Step 2:** `python3 -m unittest tests.test_bncc_import -v` → ERROR (`blob_sha1`/`ler_versao` inexistentes).
- [ ] **Step 3: Implementar** em `plano/bncc.py`.
- [ ] **Step 4:** `python3 -m unittest discover -s tests` → `OK`.
- [ ] **Step 5: Commit** `feat(bncc): versao do dataset gravada no banco`.

### Task 2: Tabela de log, exportação e avaliação (`plano/logs.py`)

**Files:** Create `plano/logs.py`; Test `tests/test_logs.py`

**Interfaces:**
- Produces: `COLUNAS: tuple[str, ...]` (a ordem dos Global Constraints); `COLUNAS_JSON = {"extracted_params", "candidate_codes", "raw_codes", "chosen_codes", "output_final_json", "field_lengths", "aparados", "no_teto"}`; `abrir(db_path: Path) -> sqlite3.Connection` (cria o diretório pai e a tabela se faltarem); `gravar(con, linha: dict) -> int` (colunas ausentes ficam nulas; chave desconhecida → `ValueError`; valores de `COLUNAS_JSON` que não sejam `None` são gravados com `json.dumps(..., ensure_ascii=False)`; booleanos como 0/1; devolve o `id`); `exportar_csv(db_path: Path, saida: Path) -> int` (cabeçalho = `COLUNAS`; devolve o número de linhas); `registrar_avaliacao(db_path: Path, id: int, usable: bool, difficulty: int, comment: str | None) -> None` (`ValueError` se `difficulty` fora de 1–5 ou `id` inexistente); `main(argv) -> int` com subcomandos `exportar --db --saida` e `avaliar --db --id --usavel sim|nao --dificuldade N [--comentario ...]` (0 ok; 2 erro de validação; 3 banco ilegível).

- [ ] **Step 1: Testes que falham:** `test_abrir_cria_diretorio_e_tabela`; `test_gravar_devolve_id_e_serializa_json` (lista em `candidate_codes` volta como JSON com acento preservado); `test_gravar_coluna_desconhecida`; `test_gravar_booleano_como_inteiro` (`bench_em_execucao=True` → 1); `test_exportar_csv` (2 linhas → arquivo com cabeçalho `COLUNAS` e 2 linhas; devolve 2); `test_avaliar_grava_e_sobrescreve`; `test_avaliar_dificuldade_fora` (0 e 6 → `ValueError`, nada gravado); `test_avaliar_id_inexistente`; `test_main_avaliar_usavel_invalido_sai_2`; `test_main_exportar_banco_inexistente_sai_3`.
- [ ] **Step 2:** `python3 -m unittest tests.test_logs -v` → ERROR (`ModuleNotFoundError`).
- [ ] **Step 3: Implementar** `plano/logs.py` (tipos: `id INTEGER PRIMARY KEY AUTOINCREMENT`; números `INTEGER`/`REAL`; o resto `TEXT`).
- [ ] **Step 4:** `python3 -m unittest discover -s tests` → `OK`.
- [ ] **Step 5: Commit** `feat(logs): tabela de geracao, exportacao csv e registro da avaliacao`.

### Task 3: Processo do `llama-server` (`plano/processo.py`)

**Files:** Create `plano/processo.py`; Test `tests/test_processo.py`

**Interfaces:**
- Produces: `achar_pid_llama(proc_root: Path = Path("/proc")) -> int | None` (pids numéricos cujo `comm` é `llama-server`; nenhum → `None`; mais de um → `ValueError("mais de um llama-server ...; use --llama-pid")`); `ler_cmdline(pid, proc_root) -> list[str]` (separado por NUL; ilegível → `[]`); `parametros_do_servidor(cmdline: list[str]) -> dict` com `threads: int | None` (`-t`/`--threads`) e `thinking: bool | None` (`--reasoning-budget 0` → `False`; outro valor → `True`; ausente → `None`); `class AmostradorRss` (contexto `with`; `AmostradorRss(pid, proc_root, intervalo=0.1)`; lê `VmRSS` em kB de `<proc_root>/<pid>/status` numa thread; `.pico_mb: float | None` em MB = kB/1024, arredondado a 0,1; pid `None` ou arquivo ilegível → `None`).

- [ ] **Step 1: Testes que falham** (com `/proc` falso em diretório temporário: `<pid>/comm`, `<pid>/cmdline`, `<pid>/status`): `test_acha_o_unico_llama_server` (outros processos com outro `comm` ignorados); `test_nenhum_llama_server`; `test_mais_de_um_llama_server`; `test_cmdline_e_parametros` (`["llama-server","-m","x.gguf","-t","2","--reasoning-budget","0"]` → `{"threads": 2, "thinking": False}`); `test_parametros_ausentes` (→ `None`, `None`); `test_reasoning_budget_diferente_de_zero` (→ `thinking True`); `test_amostrador_pega_o_pico` (o teste reescreve o `status` com 1000 kB e depois 2048 kB durante o `with`; `pico_mb == 2.0`); `test_amostrador_sem_pid` (`pico_mb is None`).
- [ ] **Step 2:** `python3 -m unittest tests.test_processo -v` → ERROR (`ModuleNotFoundError`).
- [ ] **Step 3: Implementar** `plano/processo.py` (thread `daemon`, parada por `threading.Event`, uma leitura final na saída do `with`).
- [ ] **Step 4:** `python3 -m unittest discover -s tests` → `OK`.
- [ ] **Step 5: Commit** `feat(processo): pid, parametros e pico de memoria do llama-server`.

### Task 4: Cliente em streaming e `/props` (`plano/llama.py`)

**Files:** Create `plano/llama.py`; Create `tests/fake_llama_server.py`; Test `tests/test_llama.py`

**Interfaces:**
- Produces em `plano/llama.py`: `class ErroServidor(RuntimeError)`; `@dataclass Resposta(content: str, ttft_ms: float | None, total_ms: float, usage: dict | None, timings: dict | None)`; `chat_stream(url: str, body: dict, timeout: float = 600) -> Resposta` (POST em `url + "/v1/chat/completions"` com `stream: true` forçado; lê o SSE linha a linha: `data: <json>` acumula `choices[0].delta.content` quando for texto; `data: [DONE]` encerra; guarda o último `usage` e o último `timings` vistos; `ttft_ms` = do envio ao primeiro trecho com conteúdo não vazio; falha de conexão, HTTP ≠ 200 ou JSON de trecho quebrado → `ErroServidor`); `props(url: str, timeout: float = 10) -> dict` (GET `/props`; falha → `ErroServidor`); `metricas(resposta: Resposta) -> dict` com `prompt_tokens` (`usage.prompt_tokens`, senão `timings.prompt_n + timings.cache_n`), `gen_tokens` (`usage.completion_tokens`, senão `timings.predicted_n`), `tokens_per_s` (`timings.predicted_per_second`), `ttft_ms`, `total_ms`; cada um `None` se faltar.
- Produces em `tests/fake_llama_server.py`: `ServidorFalso` (contexto `with`, porta livre; `.url`; `.trechos: list[str]` = os `data:` que o POST devolve; `.props: dict`; `.status_http`; `.requisicoes: list[dict]` com os corpos recebidos).

- [ ] **Step 1: Testes que falham:** `test_junta_conteudo_e_guarda_timings` (trechos `{"choices":[{"delta":{"content":"{\"a\":"}}]}`, `{"choices":[{"delta":{"content":"1}"}}]}`, `{"choices":[],"timings":{"prompt_n":10,"cache_n":2,"predicted_n":5,"predicted_per_second":11.5},"usage":{"prompt_tokens":12,"completion_tokens":5}}`, `[DONE]` → `content == '{"a":1}'`, `ttft_ms` e `total_ms` > 0, `metricas` com 12, 5 e 11.5); `test_sem_timings_metricas_nulas`; `test_trecho_sem_conteudo_nao_conta_para_ttft` (primeiro trecho com `delta: {}`); `test_forca_stream_true` (corpo recebido tem `"stream": true`); `test_http_500_vira_erro_servidor`; `test_servidor_fora_do_ar` (porta fechada → `ErroServidor`); `test_props`.
- [ ] **Step 2:** `python3 -m unittest tests.test_llama -v` → ERROR.
- [ ] **Step 3: Implementar** `plano/llama.py` (`urllib.request`, leitura por `readline`) e `tests/fake_llama_server.py` (`http.server.ThreadingHTTPServer` em thread).
- [ ] **Step 4:** `python3 -m unittest discover -s tests` → `OK`.
- [ ] **Step 5: Commit** `feat(llama): cliente em streaming com tempo ate o primeiro token e props`.

### Task 5: Pipeline e linha de comando (`plano/pipeline.py`, `plano/gerar.py`)

**Files:** Create `plano/pipeline.py`, `plano/gerar.py`; Test `tests/test_pipeline.py`, `tests/test_gerar.py`

**Interfaces:**
- Consumes: Tasks 1–4; `resolve_entradas`, `build_messages`, `check_output` (`plano/smoke.py`); `load_template`, `request_schema`, `TEMPLATES_DIR` (`plano/template.py`); `Indice`, `SemCandidatas` (`plano/recuperacao.py`).
- Produces em `plano/pipeline.py`:
  - `class EntradaInvalida(ValueError)`
  - `@dataclass(frozen=True) Entrada(template: str, turma: str, texto: str, etapa: str | None = None, periodo: str | None = None)` — `template` é o nome do arquivo sem `.schema.json`
  - `@dataclass(frozen=True) Config(url: str, bncc_db: Path, logs_db: Path, k: int = 8, llama_pid: int | None = None, proc_root: Path = Path("/proc"), build_info: Path = Path("/opt/llama.cpp/current/build-info.json"), bench_lock: Path = Path("/tmp/gerador-bench.lock"), app_dir: Path = <raiz do repo>, templates_dir: Path = TEMPLATES_DIR)`
  - `@dataclass Resultado(status: str, log_id: int | None, plano: dict | None, erro: str = "")`; `plano` = `{"template_id", "cabecalho": {rótulo: valor}, "habilidades": [{"codigo", "descricao_oficial"}], "campos": [{"campo", "rotulo", "texto"}]}`
  - `modelo_e_quant(model_path: str) -> tuple[str, str | None]` (`.../Qwen3.5-2B-Q4_0.gguf` → `("Qwen3.5-2B", "Q4_0")`; quantização = último trecho após `-` que case com `^(Q\d\w*|IQ\d\w*|F16|BF16|F32)$`, sem diferenciar maiúsculas; sem isso → `(nome sem .gguf, None)`)
  - `bench_em_execucao(lock: Path) -> bool` (arquivo inexistente → `False`, sem criá-lo; `flock(LOCK_SH | LOCK_NB)` falhou → `True`)
  - `gerar(entrada: Entrada, cfg: Config) -> Resultado`: segue o fluxo do spec. Entrada inválida (modelo inexistente, turma inválida, entrada faltando, texto vazio) → `EntradaInvalida` sem linha. Banco da BNCC ou de logs ilegível → `sqlite3.Error`/`OSError` propagam. `ErroServidor` em `props` ou `chat_stream` → linha `erro_servidor`. O `AmostradorRss` envolve só a chamada `chat_stream`. `app_commit` = conteúdo de `<app_dir>/VERSION` (sem arquivo → `None`); `host` = `socket.gethostname()`; `loadavg_1m` = `os.getloadavg()[0]`; `llamacpp_commit` = `commit` do `build_info` (sem arquivo → `props["build_info"]`).
- Produces em `plano/gerar.py`: `main(argv) -> int` com `--template --turma (--etapa|--periodo) --texto --url (padrão http://127.0.0.1:8080) --bncc-db --logs-db -k --llama-pid`; imprime o cabeçalho, as habilidades (`código — descrição`) e cada campo (`rótulo: texto`), depois `log: <id>`; avisos de `aparados`/`no_teto` no stderr (reusar `avisos` do `smoke`); códigos de saída dos Global Constraints.

- [ ] **Step 1: Testes que falham** em `tests/test_pipeline.py` (banco da BNCC = `FIXTURE` de `tests/test_bncc_import.py` gravado com `versao="teste"`; `ServidorFalso` devolvendo um JSON de plano de Unidade com `habilidades: ["EF06LP01"]` e os 6 campos curtos; `/proc` falso com um `llama-server` cujo cmdline tem `-t 2 --reasoning-budget 0`; `build_info` falso com `commit: "abc123"`; `props` com `model_path: "/m/Qwen3.5-2B-Q4_0.gguf"`, `default_generation_settings: {"n_ctx": 4096}`):
  - `test_modelo_e_quant` (os dois casos de `modelo_e_quant`)
  - `test_bench_lock_inexistente_e_ocupado` (inexistente → `False` e o arquivo continua inexistente; segurado com `LOCK_EX` por outro descritor → `True`)
  - `test_gera_e_grava_linha_ok`: `status == "ok"`, `plano["habilidades"][0]["descricao_oficial"]` igual ao texto da `FIXTURE`; a linha tem `template_id == "plano-unidade-neopolis/v1"`, `chosen_codes == ["EF06LP01"]`, `model == "Qwen3.5-2B"`, `quantization == "Q4_0"`, `llamacpp_commit == "abc123"`, `ctx_size == 4096`, `threads == 2`, `thinking == 0`, `bncc_versao == "teste"`, `peak_rss_mb` não nulo, `ttft_ms` e `total_ms` não nulos, `input_text` igual ao texto, `extracted_params` nulo, `host` não vazio
  - `test_sem_candidatas_grava_e_nao_chama_o_modelo` (texto sem casamento → `status == "sem_candidatas"`, `len(servidor.requisicoes) == 0`, linha gravada)
  - `test_saida_invalida` (conteúdo `"{quebrado"` → `status == "saida_invalida"`, linha com `output_json == "{quebrado"`)
  - `test_servidor_fora_do_ar` (URL de porta fechada → `status == "erro_servidor"`, linha gravada com `erro` preenchido)
  - `test_entrada_invalida_nao_grava` (plano semanal sem `periodo` → `EntradaInvalida`; banco de logs sem linhas)
  - `test_semanal_registra_aparados` (plano semanal, `desdobramentos` com 80 caracteres → linha com `aparados == ["desdobramentos"]` e `output_final_json` com o texto cortado)
  - `test_sem_llama_server_no_proc` (`/proc` vazio → `threads`, `thinking` e `peak_rss_mb` nulos; `status == "ok"`)
  - em `tests/test_gerar.py`: `test_main_ok_imprime_plano_e_log` (saída 0; stdout contém `"EF06LP01"` e `"log: "`); `test_main_sem_candidatas_sai_1`; `test_main_entrada_invalida_sai_2`; `test_main_servidor_fora_sai_3`; `test_main_banco_bncc_inexistente_sai_3` (nenhuma linha gravada).
- [ ] **Step 2:** `python3 -m unittest tests.test_pipeline tests.test_gerar -v` → ERROR (`ModuleNotFoundError`).
- [ ] **Step 3: Implementar** `plano/pipeline.py` e `plano/gerar.py`.
- [ ] **Step 4:** `python3 -m unittest discover -s tests` → `OK`.
- [ ] **Step 5: Commit** `feat(pipeline): geracao de ponta a ponta com uma linha de log por geracao`.

### Task 6: Operação na VPS, prova real e documentação

Observação, não benchmark: tempos não vão para documentos de resultado.

**Files:** Create `scripts/importar-bncc.sh`, `scripts/pull-logs.sh`; Modify `scripts/sync-code.sh`, `.gitignore`, `README.md`, `CLAUDE.md` (§7)

**Interfaces:**
- `scripts/importar-bncc.sh` (roda na VPS): baixa o `ensino-fundamental.json` do commit `7f70ff1de33c4a1cc2ed18604a45fa5c4678494f` para `/srv/gerador/data/bncc-src/`, confere o hash de blob `fd4250a52f2d9e605e612fada873ee478972154e` com `python3 -c` usando `plano.bncc.blob_sha1` (falha → sai com erro, sem importar), e roda `python3 -m plano.bncc --json ... --db /srv/gerador/data/bncc.sqlite --versao dados-2026.08`.
- `scripts/sync-code.sh`: além do `rsync` atual, grava `git rev-parse HEAD` (com sufixo `-dirty` se `git status --porcelain` não for vazio) em `/srv/gerador/app/VERSION`.
- `scripts/pull-logs.sh` (no computador): na VPS, copia `/srv/gerador/data/logs.sqlite` com `sqlite3.Connection.backup` via `python3 -c` para um arquivo temporário, traz com `rsync` para `backup/logs-<AAAAmmddTHHMMSS>.sqlite` e apaga o temporário; `backup/` entra no `.gitignore` (os logs têm o texto da professora).

- [ ] **Step 1:** Escrever os três scripts e a linha do `.gitignore`; `bash -n` em cada um → sem erro de sintaxe.
- [ ] **Step 2: Na VPS, fora das janelas do benchmark e com o lock livre:** `scripts/sync-code.sh` (local), depois `ssh vps-gerador 'bash /srv/gerador/app/scripts/importar-bncc.sh'`.
  Expected: `120 habilidades gravadas`; `cat /srv/gerador/app/VERSION` mostra o commit.
- [ ] **Step 3:** Subir o servidor como no README (`tmux new -d -s server ...`, 2B Q4_0, `-t 2 -c 4096 -np 1 --host 127.0.0.1 --port 8080 --reasoning-budget 0`) e esperar o `/health`.
- [ ] **Step 4: Gerar um plano de Unidade e um semanal** na VPS com `python3 -m plano.gerar` (os mesmos textos do README do `smoke`), banco de logs em `/srv/gerador/data/logs.sqlite`.
  Expected: saída 0 nos dois; plano impresso com descrições oficiais; `log: 1` e `log: 2`.
- [ ] **Step 5: Conferir a linha no banco:** `status`, `model`, `quantization`, `llamacpp_commit` (= o commit do benchmark), `ctx_size`, `threads` = 2, `thinking` = 0, `peak_rss_mb`, `ttft_ms`, `total_ms`, `host`, `app_commit`, `bncc_versao` = `dados-2026.08`. **Registrar no ledger se `prompt_tokens`, `gen_tokens` e `tokens_per_s` vieram preenchidos** (é a verificação pendente do spec: se o stream traz `timings`/`usage`). Derrubar o servidor (`tmux kill-session -t server`).
- [ ] **Step 6:** `scripts/pull-logs.sh` (local) → arquivo em `backup/`; `python3 -m plano.logs exportar --db backup/<arquivo> --saida /tmp/logs.csv` → 2 linhas.
- [ ] **Step 7: Documentação.** README: seção "Pipeline de geração" (importar a BNCC na VPS, subir o servidor, gerar, avaliar, exportar, backup). CLAUDE.md §7: acrescentar as colunas novas à tabela (`status`/`erro`, `host`/`app_commit`/`bncc_versao`, `periodo`, `raw_codes`, `output_final_json`, `aparados`/`no_teto`, `loadavg_1m`/`bench_em_execucao`), a regra "só gerações na VPS contam como dado" e o comando de exportação.
- [ ] **Step 8: Commit** `feat(ops): importacao da bncc e backup dos logs na vps; docs do pipeline`.
