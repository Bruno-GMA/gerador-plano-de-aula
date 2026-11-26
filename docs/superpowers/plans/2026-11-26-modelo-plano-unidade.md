# Modelo de plano "Unidade" — Plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Criar o arquivo do modelo de plano de Unidade (Neópolis/SE) e as funções que o transformam no schema enviado ao `llama-server`, e provar na VPS que a geração restrita funciona com ele.

**Architecture:** Um JSON Schema por modelo em `schemas/`, com uma chave de metadados `x-template` (rótulos, constantes, alvo de caracteres) que nunca vai para o modelo. Um módulo Python só com biblioteca padrão (`plano/template.py`) carrega o arquivo, injeta os códigos candidatos no `enum` e limpa e mede a saída. Ele serve para os testes, para o teste de fumaça na VPS e para os scripts de avaliação da fase 2. O pipeline em Next.js (outro plano) lerá o mesmo arquivo.

**Tech Stack:** Python ≥ 3.11 (somente stdlib, `unittest`), JSON Schema, `llama-server` (llama.cpp commit `239242322dc24e8c15a458b1beae5064e3358cf8`).

**Spec:** `docs/superpowers/specs/2026-11-26-modelo-plano-unidade-design.md`

## Global Constraints

- O modelo **nunca** escreve a descrição de uma habilidade: o schema só tem códigos (CLAUDE.md §5).
- Só Língua Portuguesa, 6º/7º ano; Inglês fora do escopo.
- Habilidades: `minItems` 1, `maxItems` 3, `enum` = códigos candidatos. `uniqueItems` não é suportado pelo conversor do llama.cpp: a deduplicação é feita no código.
- Textos: `minLength` 1, `maxLength` 300 (teto de segurança). O alvo de ~230 caracteres vai no prompt, não na gramática.
- Ordem das propriedades = ordem de geração: `habilidades`, `especificacoes`, `metodologia`, `atividades_avaliacoes`, `recursos_didaticos`, `referencias`, `registro_adaptacao`.
- `template_id` = `plano-unidade-neopolis/v1`.
- Nenhum número de desempenho é publicado sem medição na VPS; o teste de fumaça não é benchmark.
- Não inventar flags: toda flag do `llama-server` usada aqui foi conferida no `--help` do commit acima (`-m`, `-t`, `-c`, `--host`, `--port`, `-np`, `--reasoning-budget`).

## Review Focus

- Lista de candidatas vazia → `request_schema` gera `enum: []`, uma gramática impossível. Esperado: `ValueError` claro. (Task 2)
- Saída com código repetido, por exemplo `["EF06LP01","EF06LP01"]` (o `uniqueItems` é ignorado). Esperado: um código só, na ordem original. (Task 2)
- Texto com acentos e emojis: o tamanho é contado em caracteres (`len(str)`), não em bytes, igual ao `maxLength` da gramática. (Task 2)
- Metadados `x-template` vazando para o modelo e inflando o prompt e a gramática. Esperado: `request_schema` remove toda chave `x-*`. (Task 2)
- Mutação acidental do modelo carregado: `request_schema` chamado duas vezes com candidatas diferentes não pode alterar o dicionário original. (Task 2)

---

### Task 1: Arquivo do modelo `plano-unidade-neopolis`

**Files:**
- Create: `schemas/plano-unidade-neopolis.schema.json`
- Create: `plano/__init__.py` (vazio)
- Test: `tests/test_schema_plano.py`

**Interfaces:**
- Produces: o arquivo JSON, com:
  - `x-template`: `{"id": "plano-unidade-neopolis/v1", "tipo": "Unidade", "componente": "Língua Portuguesa", "turmas": ["6º ano", "7º ano"], "etapas": ["1º bimestre", "2º bimestre", "3º bimestre", "4º bimestre"], "alvo_caracteres": 230, "rotulos": {<campo>: <rótulo>}}`
  - rótulos: `habilidades` → "Habilidades", `especificacoes` → "Especificações", `metodologia` → "Metodologia", `atividades_avaliacoes` → "Atividades/Avaliações", `recursos_didaticos` → "Recursos didáticos", `referencias` → "Referências", `registro_adaptacao` → "Registro de adaptação"
  - `type: "object"`, `additionalProperties: false`, `required` = os 7 campos e `properties` na ordem dos Global Constraints
  - `habilidades`: `{"type":"array","items":{"type":"string","enum":[]},"minItems":1,"maxItems":3}`. O `enum` vazio é um marcador preenchido em tempo de execução.
  - os outros 6 campos: `{"type":"string","minLength":1,"maxLength":300}`

- [ ] **Step 1: Escrever os testes que falham** em `tests/test_schema_plano.py` (classe `SchemaPlanoUnidadeTest`, lendo o arquivo com `json.loads`):
  - `test_ordem_dos_campos`: `list(s["properties"]) == ORDEM` (a lista dos Global Constraints) e `s["required"] == ORDEM`
  - `test_habilidades_restritas`: `items.enum == []`, `minItems == 1`, `maxItems == 3`
  - `test_textos_com_teto`: para cada campo de texto, `type == "string"`, `minLength == 1`, `maxLength == 300`
  - `test_sem_campos_extras`: `s["additionalProperties"] is False`
  - `test_metadados`: `x-template.id == "plano-unidade-neopolis/v1"`, `alvo_caracteres == 230`, `set(rotulos) == set(ORDEM)`, `rotulos["atividades_avaliacoes"] == "Atividades/Avaliações"`, `componente == "Língua Portuguesa"`

- [ ] **Step 2: Rodar e ver falhar**
  Run: `python3 -m unittest tests.test_schema_plano -v`
  Expected: FAIL/ERROR com `FileNotFoundError`

- [ ] **Step 3: Criar o arquivo** `schemas/plano-unidade-neopolis.schema.json` conforme o bloco Interfaces (UTF-8, indentado com 2 espaços), e `plano/__init__.py` vazio.

- [ ] **Step 4: Rodar e ver passar**
  Run: `python3 -m unittest tests.test_schema_plano -v`
  Expected: 5 testes OK

- [ ] **Step 5: Commit**
  ```bash
  git add schemas/plano-unidade-neopolis.schema.json plano/__init__.py tests/test_schema_plano.py
  git commit -m "feat(schema): modelo de plano Unidade (Neopolis/SE)"
  ```

### Task 2: Funções do modelo (`plano/template.py`)

**Files:**
- Create: `plano/template.py`
- Test: `tests/test_template.py`

**Interfaces:**
- Consumes: o arquivo da Task 1.
- Produces:
  - `TEMPLATES_DIR: Path` = `<raiz do repo>/schemas`
  - `load_template(path: Path) -> dict`: o JSON inteiro, metadados incluídos.
  - `request_schema(template: dict, candidate_codes: list[str]) -> dict`: cópia profunda sem nenhuma chave que comece com `x-` (em qualquer nível), com `properties.habilidades.items.enum = candidate_codes` deduplicados na ordem. Levanta `ValueError("nenhum código candidato")` se a lista ficar vazia.
  - `clean_codes(codes: list[str], candidate_codes: list[str]) -> list[str]`: remove repetidos (mantém a primeira ocorrência e a ordem) e descarta códigos fora das candidatas.
  - `field_lengths(output: dict, template: dict) -> dict[str, int]`: para cada campo `string` do schema, `len(output.get(campo, ""))` em caracteres.

- [ ] **Step 1: Escrever os testes que falham** em `tests/test_template.py`, usando `load_template(TEMPLATES_DIR / "plano-unidade-neopolis.schema.json")`:
  - `test_request_schema_injeta_enum`: com `["EF06LP01","EF67LP03"]`, `r["properties"]["habilidades"]["items"]["enum"] == ["EF06LP01","EF67LP03"]`
  - `test_request_schema_remove_metadados`: `"x-template" not in r` e `"x-" not in json.dumps(r)`
  - `test_request_schema_nao_muta_original`: duas chamadas com listas diferentes; `t["properties"]["habilidades"]["items"]["enum"] == []` e `"x-template" in t`
  - `test_request_schema_sem_candidatas`: `assertRaises(ValueError)` para `[]`
  - `test_request_schema_deduplica_candidatas`: `["A","A","B"]` → `enum == ["A","B"]`
  - `test_clean_codes_dedup_ordem`: `clean_codes(["B","A","B"], ["A","B"]) == ["B","A"]`
  - `test_clean_codes_fora_das_candidatas`: `clean_codes(["X","A"], ["A"]) == ["A"]`
  - `test_field_lengths_caracteres`: `field_lengths({"metodologia": "ação 📚"}, t)["metodologia"] == 6`, campo ausente → `0`, e `"habilidades" not in` o resultado
  - `test_field_lengths_todos_campos_texto`: `set(field_lengths({}, t)) == {os 6 campos de texto}`

- [ ] **Step 2: Rodar e ver falhar**
  Run: `python3 -m unittest tests.test_template -v`
  Expected: ERROR com `ModuleNotFoundError: No module named 'plano.template'`

- [ ] **Step 3: Implementar as quatro funções e `TEMPLATES_DIR`** em `plano/template.py` (`copy.deepcopy` e uma remoção recursiva das chaves `x-*`; `dict.fromkeys` para deduplicar mantendo a ordem).

- [ ] **Step 4: Rodar a suíte inteira**
  Run: `python3 -m unittest discover -s tests -v`
  Expected: tudo OK (incluindo os testes do `bench/`)

- [ ] **Step 5: Commit**
  ```bash
  git add plano/template.py tests/test_template.py
  git commit -m "feat(plano): schema de requisicao, limpeza de codigos e medida dos campos"
  ```

### Task 3: Teste de fumaça da geração restrita na VPS

Prova que o `llama-server` deste commit aceita o schema e respeita `enum`, `maxItems` e `maxLength`. Não é benchmark: os tempos impressos são só informativos e não vão para documentos.

**Files:**
- Create: `plano/smoke.py`
- Modify: `scripts/sync-code.sh` (incluir `plano` e `schemas` no `rsync`)
- Modify: `README.md` (seção curta "Teste de fumaça do modelo de plano")

**Interfaces:**
- Consumes: `load_template`, `request_schema`, `clean_codes`, `field_lengths` (Task 2).
- Produces: `python3 -m plano.smoke --url URL --template PATH --codes C1 C2 ... --texto TEXTO`. Faz POST em `URL/v1/chat/completions` com `response_format = {"type": "json_schema", "json_schema": {"name": "plano", "schema": request_schema(...)}}`, `stream: false`, `temperature: 0`, e uma mensagem de sistema que pede os campos em até 230 caracteres e diz que cada habilidade é o objetivo geral. Faz o parse de `choices[0].message.content` e imprime um JSON com `ok`, `codes` (depois de `clean_codes`), `raw_codes`, `lengths` e `usage`/`timings` como vierem. Sai com 1 se o parse falhar, se `raw_codes` tiver código fora das candidatas ou mais de 3, ou se algum tamanho passar de 300.

- [ ] **Step 1: Implementar `plano/smoke.py`** com `urllib.request` (stdlib), `timeout=600`, e erros de rede indo para o stderr com saída 2.

- [ ] **Step 2: Incluir `"$REPO/plano" "$REPO/schemas"` no `rsync` de `scripts/sync-code.sh`** e rodar `scripts/sync-code.sh` (local).
  Expected: `plano/` e `schemas/` aparecem em `/srv/gerador/app/`.

- [ ] **Step 3: Subir o servidor na VPS, dentro do tmux, sem nenhum benchmark rodando** (`systemctl list-timers 'bench-*'` sem execução ativa; o lock `/tmp/gerador-bench.lock` livre):
  ```bash
  ssh -t vps-gerador 'tmux new -A -s server "/opt/llama.cpp/current/bin/llama-server -m /srv/gerador/models/Qwen3.5-2B-Q4_0.gguf -t 2 -c 4096 -np 1 --host 127.0.0.1 --port 8080 --reasoning-budget 0"'
  ```
  Expected: log com o servidor ouvindo em `127.0.0.1:8080`; `curl -s 127.0.0.1:8080/health` responde `ok`.

- [ ] **Step 4: Rodar o teste de fumaça na VPS** com candidatas reais do recorte EF06LP/EF67LP/EF69LP, copiadas do PDF oficial da BNCC (não inventar códigos; se o PDF não estiver à mão, usar só códigos já conferidos e dizer quais), e um texto livre de exemplo sem nomes de alunos:
  ```bash
  cd /srv/gerador/app && python3 -m plano.smoke --url http://127.0.0.1:8080 \
    --template schemas/plano-unidade-neopolis.schema.json --codes <5 a 8 códigos> \
    --texto "No bimestre vou trabalhar notícia: leitura de jornais, identificar fato e opinião, e no fim a turma escreve uma notícia sobre a escola."
  ```
  Expected: saída 0, `ok: true`, 1 a 3 `codes`, todos os `lengths` ≤ 300. Anote os `lengths` e os `timings` no PR como observação, não como resultado.

- [ ] **Step 5: Derrubar o servidor** (`ssh vps-gerador tmux kill-session -t server`) para não disputar CPU com os benchmarks.

- [ ] **Step 6: Documentar no README** o comando do Step 3 e o do Step 4 e commitar:
  ```bash
  git add plano/smoke.py scripts/sync-code.sh README.md
  git commit -m "feat(plano): teste de fumaca da geracao restrita no llama-server"
  ```

### Task 4: Atualizar o CLAUDE.md

**Files:**
- Modify: `CLAUDE.md` (§6 "Schema do plano de aula: PENDENTE", tabela do §7, checklist do §11)

- [ ] **Step 1: §6:** trocar o parágrafo "Schema do plano de aula: PENDENTE…" por: o primeiro modelo é `schemas/plano-unidade-neopolis.schema.json` (plano de Unidade = bimestre, até 3 habilidades, 6 textos de ~230 caracteres, princípio de UX do texto livre). Um arquivo por modelo; um segundo modelo virá. Turma e etapa vêm do formulário. Link para o spec.
- [ ] **Step 2: §7:** acrescentar à tabela as linhas `template_id`, `turma`, `etapa` (reprodutibilidade/contexto) e `field_lengths` (JSON; medir o respeito ao alvo de 230 caracteres).
- [ ] **Step 3: §11:** marcar `[x]` "Modelo de plano de aula da professora → schema JSON definitivo" com "(1º modelo: Unidade, 2026-11-26; 2º modelo pendente)".
- [ ] **Step 4: Commit**
  ```bash
  git add CLAUDE.md
  git commit -m "docs: registra o modelo de plano Unidade no contexto do projeto"
  ```
