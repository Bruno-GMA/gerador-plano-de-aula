# Modelo de plano semanal "Penedo" — Plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Adicionar o segundo modelo de plano (`plano-semanal-penedo`) e tornar o prompt e as checagens genéricos o bastante para servirem aos dois modelos, provando o semanal na VPS.

**Architecture:** Cada modelo continua sendo um JSON Schema em `schemas/`, com metadados `x-template` que nunca vão ao modelo de linguagem. Os metadados ganham `entradas`, `descricoes` e textos do prompt, de modo que `plano/smoke.py::build_messages` deixa de ter texto específico do plano de Unidade. Uma checagem genérica garante que todo arquivo em `schemas/` está completo.

**Tech Stack:** Python ≥ 3.11 (somente stdlib, `unittest`), JSON Schema, `llama-server` (llama.cpp commit `239242322dc24e8c15a458b1beae5064e3358cf8`).

**Spec:** `docs/superpowers/specs/2026-12-01-modelo-plano-semanal-penedo-design.md` (o plano de Unidade segue em `docs/superpowers/specs/2026-11-26-modelo-plano-unidade-design.md`, sem mudança de limites).

## Global Constraints

- `template_id` = `plano-semanal-penedo/v1`; arquivo `schemas/plano-semanal-penedo.schema.json`; `tipo` "Semanal"; `componente` "Língua Portuguesa"; turmas "6º ano" e "7º ano".
- Ordem de geração do semanal: `habilidades`, `desdobramentos`, `resultado_avaliacao`.
- Semanal: `desdobramentos` `maxLength` **60**, `resultado_avaliacao` `maxLength` **90**, ambos `minLength` 1 (o limite da professora é o teto da gramática).
- Plano de Unidade **não muda**: alvo 230 no prompt, `maxLength` 300 no schema, 7 campos, `template_id` `plano-unidade-neopolis/v1`.
- Habilidades: `minItems` 1, `maxItems` 3, `enum` = candidatas; `uniqueItems` não é usado (a gramática não o suporta); repetidos removidos no código.
- **Sem campo de status** ("Introduzida/Em andamento/Concluída" não vira propriedade). Sem busca da semana anterior. Nenhum nome de aluno no prompt ou no plano.
- Não inventar códigos BNCC; o modelo nunca escreve a descrição de uma habilidade.
- Só biblioteca padrão do Python. Comandos de teste: `python3 -m unittest discover -s tests`.
- Commits pequenos, **sem** `Co-Authored-By` nem rodapé de IA (regra do autor, vale mais que o padrão da ferramenta).
- Não rodar o `llama-server` na VPS dentro de 03:00–04:40 e 15:00–16:40 (Brasília), nem com o lock `/tmp/gerador-bench.lock` ocupado (timer noturno).

## Review Focus

- Template exige uma entrada (ex.: `periodo`) que não foi passada → erro claro, nunca "None" no prompt. (Task 3)
- Texto do semanal com exatamente 60/90 caracteres → válido, mas sinalizado como possível corte; 61/91 → inválido. (Task 3)
- Texto com acentos no limite (60 caracteres com `á`, 120 bytes) → conta caracteres, não bytes. (Task 3)
- Vazamento entre modelos: o prompt do semanal sem "bimestre"/"Etapa"; o de Unidade sem "Período"/"semana". (Task 3)
- Um terceiro arquivo em `schemas/` com rótulo ou descrição faltando, ou `id` diferente do nome do arquivo, quebra a suíte sozinho. (Task 1)

---

### Task 1: Metadados genéricos e checagem de todos os modelos

**Files:**
- Modify: `schemas/plano-unidade-neopolis.schema.json` (somente `x-template`)
- Modify: `plano/template.py`
- Test: `tests/test_template.py` (acrescentar), `tests/test_templates_genericos.py` (criar)

**Interfaces:**
- Produces em `plano/template.py`:
  - `ENTRADA_ROTULOS: dict[str, str]` = `{"turma": "Turma", "etapa": "Etapa", "periodo": "Período"}`
  - `alvo_por_campo(template: dict) -> dict[str, int]`: para cada propriedade `type == "string"`: se `x-template.alvo_caracteres` é `int`, esse valor; se é `dict`, o valor do campo, e `ValueError("alvo_caracteres sem campo <nome>")` se faltar. Habilidades não entram.
- Novas chaves em `x-template` do plano de Unidade (cópia exata):
  - `entradas`: `["turma", "etapa"]`
  - `prompt_plano`: `"plano de Unidade (um bimestre inteiro)"`
  - `prompt_texto_livre`: `"Como pensei o bimestre"`
  - `descricoes`:

| campo | descrição |
|---|---|
| `habilidades` | o objetivo geral do plano; escolha as mais ligadas às atividades descritas |
| `especificacoes` | os pequenos passos para atingir as habilidades |
| `metodologia` | como as aulas serão conduzidas |
| `atividades_avaliacoes` | descrição das atividades e avaliações feitas com os alunos |
| `recursos_didaticos` | materiais e recursos usados nas aulas |
| `referencias` | textos e fontes usados no planejamento |
| `registro_adaptacao` | como texto, atividade e jogo serão adaptados ao nível de cada aluno, sem identificar nenhum aluno |

- [ ] **Step 0: Preparar o branch.** `git switch -c feat/plano-semanal-penedo` a partir do `dev`. As mudanças de documentação ainda não commitadas (CLAUDE.md, `docs/ops/keepalive.md`, `docs/bncc/conferencia-amostra.md`, o spec do semanal e este plano) entram num commit separado antes de tudo: `git add` desses arquivos e `git commit -m "docs: registra confirmacoes do autor e design do plano semanal Penedo"`.

- [ ] **Step 1: Escrever os testes que falham.**
  - `tests/test_template.py`: `test_alvo_por_campo_inteiro` (Unidade → os 6 textos valem 230 e `"habilidades"` não aparece); `test_alvo_por_campo_dict` (template mínimo com `alvo_caracteres = {"a": 5, "b": 7}` e duas propriedades string → `{"a": 5, "b": 7}`); `test_alvo_por_campo_dict_incompleto` (campo sem entrada → `ValueError`).
  - `tests/test_templates_genericos.py`, classe `TodosOsModelosTest`, percorrendo `sorted(TEMPLATES_DIR.glob("*.schema.json"))` com `subTest(arquivo=...)`: `test_id_bate_com_arquivo` (`x-template.id == f"{stem}/v1"`, `stem` = nome sem `.schema.json`); `test_habilidades_primeiro_e_required_na_ordem` (`list(properties)[0] == "habilidades"` e `required == list(properties)`); `test_rotulos_e_descricoes_cobrem_propriedades` (`set(rotulos) == set(descricoes) == set(properties)`); `test_entradas_conhecidas` (`entradas` não vazia e contida em `ENTRADA_ROTULOS`); `test_prompt_e_alvos_presentes` (`prompt_plano` e `prompt_texto_livre` não vazios; `alvo_por_campo` não levanta).

- [ ] **Step 2: Rodar e ver falhar.**
  Run: `python3 -m unittest tests.test_template tests.test_templates_genericos -v`
  Expected: ERROR com `ImportError: cannot import name 'alvo_por_campo'` (e `ENTRADA_ROTULOS`)

- [ ] **Step 3: Implementar** `ENTRADA_ROTULOS` e `alvo_por_campo` em `plano/template.py` e acrescentar as quatro chaves ao `x-template` do plano de Unidade (JSON indentado com 2 espaços, UTF-8).

- [ ] **Step 4: Rodar a suíte inteira.**
  Run: `python3 -m unittest discover -s tests`
  Expected: `OK` (os testes antigos de `test_schema_plano.py` continuam passando: `alvo_caracteres` segue 230)

- [ ] **Step 5: Commit**
  ```bash
  git add schemas/plano-unidade-neopolis.schema.json plano/template.py tests/test_template.py tests/test_templates_genericos.py
  git commit -m "feat(plano): metadados genericos dos modelos e checagem de todos os schemas"
  ```

### Task 2: Arquivo do modelo `plano-semanal-penedo`

**Files:**
- Create: `schemas/plano-semanal-penedo.schema.json`
- Test: `tests/test_schema_plano_semanal.py`

**Interfaces:**
- Consumes: `alvo_por_campo`, `ENTRADA_ROTULOS` (Task 1) e a checagem genérica, que passa a cobrir o arquivo novo.
- Produces: o arquivo, com:
  - `type: "object"`, `additionalProperties: false`, `required` = `properties` = `["habilidades", "desdobramentos", "resultado_avaliacao"]`
  - `habilidades`: `{"type":"array","items":{"type":"string","enum":[]},"minItems":1,"maxItems":3}`
  - `desdobramentos`: `{"type":"string","minLength":1,"maxLength":60}`; `resultado_avaliacao`: `{"type":"string","minLength":1,"maxLength":90}`
  - `x-template`: `id` `plano-semanal-penedo/v1`, `tipo` "Semanal", `componente` "Língua Portuguesa", `turmas` `["6º ano","7º ano"]`, `entradas` `["turma","periodo"]` (sem chave `etapas`), `alvo_caracteres` `{"desdobramentos": 60, "resultado_avaliacao": 90}`, `prompt_plano` "plano semanal", `prompt_texto_livre` "Como pensei a semana", `rotulos` (`habilidades` "Habilidades", `desdobramentos` "Desdobramentos didático-pedagógicos (DesDP)", `resultado_avaliacao` "Resultado da avaliação") e `descricoes`:

| campo | descrição |
|---|---|
| `habilidades` | o objetivo da semana; escolha as mais ligadas às atividades descritas |
| `desdobramentos` | as atividades feitas em sala, em poucas palavras (ex.: leitura de texto, produção de texto) |
| `resultado_avaliacao` | como a avaliação aparece ao fim da semana (ex.: apresentação em sala, revisão, entrega de trabalhos); se a professora disser que a atividade continua ou encerra um projeto, a redação deve mostrar isso |

- [ ] **Step 1: Escrever os testes que falham** em `tests/test_schema_plano_semanal.py` (classe `SchemaPlanoSemanalTest`, lendo o arquivo com `json.loads`): `test_ordem_dos_campos`; `test_habilidades_restritas` (igual ao de Unidade); `test_textos_com_teto_da_professora` (60 e 90, `minLength` 1); `test_sem_campos_extras`; `test_sem_campo_de_status` (nenhuma propriedade com "status" no nome); `test_metadados` (`id`, `tipo`, `entradas == ["turma","periodo"]`, `"etapas" not in x-template`, `alvo_caracteres` como no bloco acima, os três rótulos exatos).

- [ ] **Step 2: Rodar e ver falhar.**
  Run: `python3 -m unittest tests.test_schema_plano_semanal -v`
  Expected: ERROR com `FileNotFoundError`

- [ ] **Step 3: Criar o arquivo** `schemas/plano-semanal-penedo.schema.json` conforme o bloco Interfaces (UTF-8, 2 espaços).

- [ ] **Step 4: Rodar a suíte inteira.**
  Run: `python3 -m unittest discover -s tests`
  Expected: `OK`, incluindo `test_templates_genericos` rodando também para o arquivo novo

- [ ] **Step 5: Commit**
  ```bash
  git add schemas/plano-semanal-penedo.schema.json tests/test_schema_plano_semanal.py
  git commit -m "feat(schema): modelo de plano semanal Penedo"
  ```

### Task 3: Prompt e checagem genéricos em `plano/smoke.py`

**Files:**
- Modify: `plano/smoke.py`
- Modify: `tests/test_smoke.py`

**Interfaces:**
- Consumes: `alvo_por_campo`, `ENTRADA_ROTULOS` (Task 1) e os dois schemas.
- Produces em `plano/smoke.py`:
  - `resolve_entradas(template: dict, valores: dict[str, str | None]) -> dict[str, str]`: devolve só as chaves de `x-template.entradas`, na ordem delas; `ValueError("falta a entrada: <chave>")` se faltar ou estiver vazia.
  - `build_messages(template: dict, candidatas: dict[str, str], texto: str, entradas: dict[str, str]) -> list[dict]` (substitui a assinatura com `turma`/`etapa`). Formato fixado:
    - sistema, 1ª frase: `f"Você ajuda uma professora de {componente} a montar um {prompt_plano}. Responda só com o JSON pedido."`
    - uma linha por campo, na ordem das propriedades: habilidades → `"- Habilidades (escolha de {min} a {max} da lista): {descricao}"`; texto → `"- {rotulo} (até {alvo} caracteres): {descricao}"`, com `alvo` vindo de `alvo_por_campo`
    - a lista `"{codigo}: {descricao}"` das candidatas e o aviso de não citar nomes de alunos
    - usuário: `"{Rotulo}: {valor}. ..."` com as entradas na ordem de `entradas` (rótulos de `ENTRADA_ROTULOS`), depois `"\n{prompt_texto_livre}:\n{texto}"`
  - `check_output` ganha a chave `"no_teto": list[str]`: campos de texto cujo tamanho é igual ao `maxLength` (informativa, não reprova).
  - CLI: nova flag `--periodo`; `--turma` (padrão "6º ano") e `--etapa` (padrão "1º bimestre") continuam; um erro de `resolve_entradas` sai com código 2 e a mensagem em stderr.

- [ ] **Step 1: Escrever os testes que falham** em `tests/test_smoke.py` (atualizar `BuildMessagesTest`; manter `CheckOutputTest`):
  - `test_unidade_prompt` (entradas `{"turma": "6º ano", "etapa": "2º bimestre"}`): contém `"montar um plano de Unidade (um bimestre inteiro)"`, `"- Metodologia (até 230 caracteres): como as aulas serão conduzidas"`, `"Turma: 6º ano. Etapa: 2º bimestre."`, `"Como pensei o bimestre:"`, `"EF67LP03: Desc dois."`; **não** contém `"Período"`.
  - `test_semanal_prompt` (entradas `{"turma": "6º ano", "periodo": "30/11 a 04/12"}`): contém `"montar um plano semanal"`, `"- Desdobramentos didático-pedagógicos (DesDP) (até 60 caracteres): as atividades feitas em sala"`, `"(até 90 caracteres)"`, `"Turma: 6º ano. Período: 30/11 a 04/12."`, `"Como pensei a semana:"`, `"- Habilidades (escolha de 1 a 3 da lista):"`; **não** contém `"bimestre"` nem `"Etapa"` (cuidado: a lista de candidatas de teste não pode conter essas palavras).
  - `test_resolve_entradas_falta_periodo` (`resolve_entradas(semanal, {"turma": "6º ano", "periodo": None})` → `ValueError` com `"periodo"` na mensagem); `test_resolve_entradas_ignora_extras` (valores com `etapa` para o semanal → só `turma` e `periodo` no resultado).
  - `CheckOutputTest` com o semanal: `test_semanal_no_limite` (`desdobramentos` com 60 caracteres, `resultado_avaliacao` curto → `ok` verdadeiro e `no_teto == ["desdobramentos"]`); `test_semanal_acima_do_limite` (61 e 91 caracteres → `ok` falso, um teste para cada campo); `test_semanal_acentos_contam_caracteres` (`"á" * 60` em `desdobramentos` → `ok` verdadeiro, embora tenha 120 bytes). Saída de exemplo montada como no `saida()` existente, só com os 3 campos do semanal.

- [ ] **Step 2: Rodar e ver falhar.**
  Run: `python3 -m unittest tests.test_smoke -v`
  Expected: ERROR/FAIL (`resolve_entradas` inexistente; `build_messages` com assinatura antiga)

- [ ] **Step 3: Implementar** `resolve_entradas`, a nova `build_messages`, `no_teto` em `check_output` e o ajuste do CLI em `plano/smoke.py`. Reaproveitar `field_lengths` e o `teto` já calculado em `check_output`.

- [ ] **Step 4: Rodar a suíte inteira.**
  Run: `python3 -m unittest discover -s tests`
  Expected: `OK`

- [ ] **Step 5: Commit**
  ```bash
  git add plano/smoke.py tests/test_smoke.py
  git commit -m "feat(plano): prompt e checagem genericos para os dois modelos de plano"
  ```

### Task 4: Prova na VPS e documentação

Observação, não benchmark: os tempos impressos não vão para nenhum documento.

**Files:**
- Modify: `README.md` (seção "Teste de fumaça do modelo de plano")
- Modify: `CLAUDE.md` (§6 "Modelo de plano" e §11, primeira pendência)

**Interfaces:**
- Consumes: CLI de `plano.smoke` (Task 3), os dois schemas, `plano/exemplos/candidatas-noticia.json`.

- [ ] **Step 1: Conferir que a VPS está livre** e sincronizar: `ssh vps-gerador 'date -u; flock -n /tmp/gerador-bench.lock true && echo LOCK_LIVRE'` (fora das janelas 03:00–04:40 e 15:00–16:40 de Brasília; se o lock estiver ocupado, esperar); depois `scripts/sync-code.sh`.
  Expected: `LOCK_LIVRE`; `plano/` e `schemas/` atualizados em `/srv/gerador/app/`.

- [ ] **Step 2: Subir o servidor** com o mesmo comando do README (Qwen3.5-2B Q4_0, `-t 2 -c 4096 -np 1 --host 127.0.0.1 --port 8080 --reasoning-budget 0`) em `tmux new -d -s server` e esperar `curl -sf 127.0.0.1:8080/health`.
  Expected: `{"status":"ok"}`

- [ ] **Step 3: Rodar o semanal** na VPS:
  ```bash
  cd /srv/gerador/app && python3 -m plano.smoke --url http://127.0.0.1:8080 \
    --template schemas/plano-semanal-penedo.schema.json \
    --candidatas plano/exemplos/candidatas-noticia.json --turma "6º ano" --periodo "30/11 a 04/12" \
    --texto "Nesta semana a turma revisa a notícia sobre a escola e entrega o trabalho na sexta-feira."
  ```
  Expected: saída 0, `ok: true`, 1 a 3 `codes` válidos, `desdobramentos` ≤ 60 e `resultado_avaliacao` ≤ 90 caracteres. Anotar `lengths` e `no_teto` para o PR, como observação.

- [ ] **Step 4: Repetir o plano de Unidade** (comando já no README, `--etapa "2º bimestre"`) e anotar o `registro_adaptacao` gerado, para comparar com o teste anterior (que saiu fora do propósito). Depois `ssh vps-gerador tmux kill-session -t server`.
  Expected: saída 0, `ok: true`; o texto do `registro_adaptacao` descreve adaptação ao nível dos alunos (julgar lendo o texto; se ainda sair fora do propósito, relatar no PR, sem ajustar a descrição às cegas).

- [ ] **Step 5: Atualizar a documentação.** README: acrescentar o comando do semanal (Step 3) à seção de fumaça. CLAUDE.md §6: o segundo modelo é o plano semanal `plano-semanal-penedo` (DesDP até 60 e resultado da avaliação até 90 caracteres, sem campo de status; design em `docs/superpowers/specs/2026-12-01-modelo-plano-semanal-penedo-design.md`); §11, primeira pendência: "2º modelo: semanal Penedo, 2026-12-01".

- [ ] **Step 6: Commit**
  ```bash
  git add README.md CLAUDE.md
  git commit -m "docs: plano semanal Penedo no README e no contexto do projeto"
  ```
