# Recuperação das habilidades candidatas — Plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dado o texto livre e a turma, devolver as habilidades candidatas (BM25 sobre o recorte da BNCC) e medir a qualidade com exemplos rotulados.

**Architecture:** O importador passa a gravar nomes legíveis; `plano/recuperacao.py` carrega o SQLite em um índice BM25 em memória (120 habilidades) e responde consultas filtradas por ano; `plano/avaliar_recuperacao.py` calcula recall@k contra exemplos rotulados.

**Tech Stack:** Python ≥ 3.11 (somente stdlib, `unittest`), SQLite.

**Spec:** `docs/superpowers/specs/2026-12-02-recuperacao-habilidades-design.md`

## Global Constraints

- Só biblioteca padrão. Sem embeddings, sem banco vetorial, sem extração por SLM.
- A descrição de uma habilidade vem do banco, intacta; códigos nunca são inventados.
- Turmas aceitas: `"6º ano"` e `"7º ano"`. Ano filtra por pertencimento (`"6,7,8,9"` vale para 6 e para 7).
- `k` padrão 8; BM25 com k1 = 1,5 e b = 0,75; empate ordenado pelo código (crescente); só pontuação > 0.
- Nenhum casamento → `SemCandidatas(ValueError)`.
- Dados: bncc-dados `dados-2026.08`, commit `7f70ff1de33c4a1cc2ed18604a45fa5c4678494f`, **CC BY 4.0**: o crédito "bncc.dev (mantido pela Profy)" com link para o repositório aparece onde o README descrever a importação.
- Commits pequenos, **sem** `Co-Authored-By` nem rodapé de IA (regra do autor). Testes: `python3 -m unittest discover -s tests`.

## Review Focus

- Texto vazio ou só com stopwords → `SemCandidatas`, não lista vazia silenciosa. (Task 2)
- Turma inválida ("8º ano", "6º", "") → `ValueError` claro. (Task 2)
- Habilidade de vários anos aparece para 6º e 7º; habilidade só do 7º não aparece para o 6º. (Task 2)
- Consulta em MAIÚSCULAS e com acento casa com o texto sem acento. (Task 2)
- Rótulo de avaliação com código inexistente ou de outro ano → erro claro, nunca recall errado em silêncio. (Task 3)
- Nome ausente em `contextos_organizacao` → cai no id sem quebrar. (Task 1)

---

### Task 1: Importador grava nomes legíveis

**Files:**
- Modify: `plano/bncc.py` (`extract`, `_linha`)
- Test: `tests/test_bncc_import.py`

**Interfaces:**
- Produces: `extract(data) -> list[dict]` com `pratica_de_linguagem`, `campo_de_atuacao` (nomes unidos por `"; "`) e `objeto_de_conhecimento` como **nomes**; um id sem nome em `contextos_organizacao` fica como o próprio id. Os nomes vêm de qualquer dict do arquivo com as chaves `id` e `nome`.

- [ ] **Step 1: Atualizar os testes (falham).** Em `FIXTURE`, acrescentar a chave `"contextos_organizacao": [{"id": "campo-jornalistico", "nome": "Campo jornalístico/midiático"}, {"id": "prat-leitura", "nome": "Leitura"}, {"id": "oc-a", "nome": "Objeto A"}, {"id": "oc-b", "nome": "Objeto B"}]` (o id `oc-c` e o campo `x` ficam sem nome de propósito). Em `test_campos_minimos`: `pratica_de_linguagem == "Leitura"`, `campo_de_atuacao == "Campo jornalístico/midiático"`, `objeto_de_conhecimento == "Objeto A; Objeto B"`. Novo `test_nome_ausente_cai_no_id`: para `EF69LP03`, `objeto_de_conhecimento == "oc-c"` e `campo_de_atuacao == "x"`, `pratica_de_linguagem == "Leitura"`.
- [ ] **Step 2: Rodar e ver falhar.**
  Run: `python3 -m unittest tests.test_bncc_import -v`
  Expected: FAIL em `test_campos_minimos` (valor é o id) e em `test_nome_ausente_cai_no_id`
- [ ] **Step 3: Implementar** a resolução em `plano/bncc.py`: montar o dicionário `id → nome` uma vez em `extract` (percorrendo o JSON) e passá-lo a `_linha(h, nomes)`, com fallback para o id.
- [ ] **Step 4: Rodar a suíte.**
  Run: `python3 -m unittest discover -s tests`
  Expected: `OK`
- [ ] **Step 5: Reimportar o dado real e conferir** (o arquivo vem do commit fixado; o hash confirma que é o mesmo dado): 
  ```bash
  mkdir -p /home/bruno/.claude/jobs/cbb927b6/tmp/bncc-dados && cd /home/bruno/.claude/jobs/cbb927b6/tmp/bncc-dados
  curl -sL -o ef.json https://raw.githubusercontent.com/bncc-dev/bncc-dados/7f70ff1de33c4a1cc2ed18604a45fa5c4678494f/dados/bncc-2018/ensino-fundamental.json
  git hash-object ef.json
  ```
  Expected: `fd4250a52f2d9e605e612fada873ee478972154e`. Depois, na raiz do repositório: `python3 -m plano.bncc --json <caminho>/ef.json --db data/bncc.sqlite` imprime `120 habilidades gravadas`, e `sqlite3`/Python mostra **0** linhas com `campo_de_atuacao`, `pratica_de_linguagem` ou `objeto_de_conhecimento` começando por `ef-comp`.
- [ ] **Step 6: Commit**
  ```bash
  git add plano/bncc.py tests/test_bncc_import.py
  git commit -m "fix(bncc): grava nomes legiveis de pratica, campo e objeto em vez dos ids"
  ```

### Task 2: Índice BM25 e candidatas (`plano/recuperacao.py`)

**Files:**
- Create: `plano/recuperacao.py`
- Test: `tests/test_recuperacao.py`

**Interfaces:**
- Consumes: tabela `habilidade` gravada por `plano.bncc.build_db` (colunas `codigo`, `ano` como `"6"` ou `"6,7,8,9"`, `descricao_oficial`, `pratica_de_linguagem`, `campo_de_atuacao`, `objeto_de_conhecimento`).
- Produces em `plano/recuperacao.py`:
  - `class SemCandidatas(ValueError)`
  - `STOPWORDS: frozenset[str]` (inclui as palavras de meta: turma, aula, aulas, bimestre, semana, vai, vou, vamos, fim, trabalhar)
  - `tokens(texto: str) -> list[str]`: minúsculas, sem acentos, só `[a-z0-9]`, descarta palavras com menos de 3 letras e stopwords; plural simplificado (primeira regra que casar, em palavra com mais de 4 letras): `oes`/`aes` → `ao`, `ais` → `al`, `eis` → `el`, `res` → `r`, `ns` → `m`, `s` final removido.
  - `ano_da_turma(turma: str) -> int`: `"6º ano"` → 6, `"7º ano"` → 7; qualquer outra coisa → `ValueError`.
  - `@dataclass(frozen=True) Habilidade(codigo: str, anos: frozenset[int], descricao_oficial: str, contexto: str = "")`
  - `@dataclass(frozen=True) Candidata(codigo: str, descricao_oficial: str, score: float)`
  - `class Indice`: `__init__(self, habilidades: list[Habilidade])`; `@classmethod desde_db(cls, db_path: Path) -> Indice`; `candidatas(self, texto: str, turma: str, k: int = 8) -> list[Candidata]`. O texto de busca de cada habilidade é `descricao_oficial + " " + contexto`; em `desde_db`, `contexto` junta prática, campo e objeto.

- [ ] **Step 1: Escrever os testes que falham** em `tests/test_recuperacao.py`, com este conjunto sintético (`H`):
  `EF06LP02` anos {6}: "Estabelecer relação entre os gêneros jornalísticos, compreendendo a centralidade da notícia." · `EF67LP09` {6,7}: "Planejar notícia impressa e para circulação em outras mídias." · `EF07LP07` {7}: "Identificar a estrutura básica da oração: sujeito e predicado." · `EF69LP53` {6,7,8,9}: "Ler em voz alta textos literários, contos e poemas.". Testes:
  - `test_tokens_sem_acento_e_minusculas`: `tokens("NOTÍCIA Jornais") == ["noticia", "jornal"]`
  - `test_tokens_descarta_stopwords_e_palavras_curtas`: `tokens("a turma vai ler os textos de aula") == ["ler", "texto"]`
  - `test_tokens_plural`: `tokens("relações") == ["relacao"]`, `tokens("contos") == ["conto"]`, `tokens("flores") == ["flor"]`
  - `test_ano_da_turma`: 6 e 7 para as turmas válidas; `assertRaises(ValueError)` para `"8º ano"`, `"6º"` e `""`
  - `test_ranqueia_por_relevancia`: consulta "notícia sobre a escola", `"6º ano"` → os dois primeiros códigos formam o conjunto `{"EF06LP02", "EF67LP09"}` e `EF69LP53` não aparece
  - `test_filtra_por_ano`: "oração sujeito predicado" com `"6º ano"` → `SemCandidatas`; com `"7º ano"` → `["EF07LP07"]`
  - `test_habilidade_de_varios_anos`: "contos e poemas" devolve `EF69LP53` para `"6º ano"` e para `"7º ano"`
  - `test_ignora_maiusculas_e_acentos`: "NOTICIA" e "notícia" dão a mesma lista de códigos
  - `test_empate_ordena_por_codigo`: duas habilidades com a mesma descrição e os códigos `EF06LP91` e `EF06LP90`, nessa ordem na lista de entrada, saem como `["EF06LP90", "EF06LP91"]`
  - `test_k_limita_o_resultado`: `k=1` devolve 1 candidata
  - `test_so_pontuacao_positiva`: a consulta "notícia" não devolve habilidade sem a palavra (`len` < número de habilidades do ano)
  - `test_texto_vazio_ou_so_stopwords`: `""` e `"a de o"` → `SemCandidatas`
  - `test_descricao_oficial_intacta`: `cand.descricao_oficial` é igual à string original (acentos e pontuação incluídos) e `cand.score > 0`
  - `test_desde_db_e_contexto_entra_na_busca`: gravar `FIXTURE` de `tests/test_bncc_import.py` (importar de lá) com `build_db` em diretório temporário; `Indice.desde_db(db).candidatas("campo jornalístico", "6º ano")` contém `EF06LP01` (casa só pelo nome do campo, que está no contexto)
- [ ] **Step 2: Rodar e ver falhar.**
  Run: `python3 -m unittest tests.test_recuperacao -v`
  Expected: ERROR com `ModuleNotFoundError: No module named 'plano.recuperacao'`
- [ ] **Step 3: Implementar** `plano/recuperacao.py` conforme o bloco Interfaces. BM25: `idf = log(1 + (N - df + 0.5) / (df + 0.5))`, termo da consulta contado uma vez (conjunto), frequência de termo `f` no documento, `score += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * len(doc) / media))`. O `df` e a média de tamanho são calculados sobre **todas** as 120 habilidades (não só as do ano) para o idf não depender da turma.
- [ ] **Step 4: Rodar a suíte.**
  Run: `python3 -m unittest discover -s tests`
  Expected: `OK`
- [ ] **Step 5: Commit**
  ```bash
  git add plano/recuperacao.py tests/test_recuperacao.py
  git commit -m "feat(recuperacao): indice BM25 das habilidades com filtro por ano"
  ```

### Task 3: Avaliação, linha de comando e README

**Files:**
- Create: `plano/avaliar_recuperacao.py`
- Modify: `plano/recuperacao.py` (acrescentar `main`)
- Modify: `README.md` (seção "Recuperação das habilidades")
- Test: `tests/test_avaliar_recuperacao.py`

**Interfaces:**
- Consumes: `Indice`, `Candidata`, `SemCandidatas`, `ano_da_turma` (Task 2).
- Produces em `plano/avaliar_recuperacao.py`:
  - `validar_exemplos(indice: Indice, exemplos: list[dict]) -> None`: cada exemplo é `{"texto": str, "turma": str, "codigos": list[str]}`; `ValueError("exemplo <i>: ...")` se `texto` vazio, turma inválida, `codigos` vazio, ou algum código que não exista para o ano da turma. `Indice` ganha `codigos_do_ano(self, ano: int) -> set[str]`.
  - `avaliar(indice: Indice, exemplos: list[dict], ks: list[int]) -> dict`: devolve `{"n": int, "ks": {k: {"recall": float, "algum": float}}, "falhas": [{"texto", "turma", "esperados", "faltando"}]}`. `recall@k` = média por exemplo de `|esperados ∩ top-k| / |esperados|`; `algum@k` = fração de exemplos com ao menos 1 acerto; `SemCandidatas` conta como lista vazia; `falhas` usa o maior `k` e lista os exemplos com algum código esperado faltando.
  - `main(argv: list[str]) -> int`: `--db`, `--exemplos <json>`, `--k` (um ou mais inteiros, padrão `5 8`); imprime `recall@<k>=<0.00>  algum@<k>=<0.00>` por `k` e as falhas; 0 se sucesso, 2 se `validar_exemplos` falhar.
- Produces em `plano/recuperacao.py`: `main(argv: list[str]) -> int` com `--db`, `--turma`, `--texto`, `-k` (padrão 8), `--saida <json>` opcional. Imprime uma linha por candidata (`<score com 2 casas> <codigo> <descricao cortada em 90 caracteres>`); com `--saida`, grava `{codigo: descricao_oficial}` (formato do `--candidatas` do `plano.smoke`); `SemCandidatas` → mensagem em stderr ("descreva um pouco mais...") e saída 1; turma inválida → saída 2.

- [ ] **Step 1: Escrever os testes que falham** em `tests/test_avaliar_recuperacao.py`, com o conjunto sintético `H` da Task 2 (copiar as quatro habilidades) e `Indice(H)`:
  - `test_recall_e_algum`: `ex1` = texto "gêneros jornalísticos centralidade", 6º ano, códigos `["EF06LP02"]`; `ex2` = texto "planejar notícia impressa circulação mídias", 6º ano, códigos `["EF67LP09", "EF06LP02"]` → `avaliar(..., ks=[1, 2])`: `recall@1 == 0.75`, `algum@1 == 1.0`, `recall@2 == 1.0`
  - `test_sem_candidatas_conta_como_zero`: texto "xyzw qwerty", códigos `["EF06LP02"]` → `recall@1 == 0.0`, `algum@1 == 0.0` e 1 item em `falhas`
  - `test_falhas_trazem_o_que_faltou`: exemplo com `faltando == ["EF06LP02"]` quando ela não está no top-`k` máximo
  - `test_validar_codigo_desconhecido`: `ValueError` cuja mensagem contém `"exemplo 0"` e `"EF00LP00"`
  - `test_validar_codigo_de_outro_ano`: rótulo `EF07LP07` com turma `"6º ano"` → `ValueError`
  - `test_validar_exemplo_incompleto`: `texto` vazio e `codigos` vazio → `ValueError` (um teste por caso)
  - `test_main_avaliar_imprime_recall`: banco temporário gravado com `FIXTURE` (como na Task 2), arquivo de exemplos temporário com 1 exemplo (`"campo jornalístico leitura"`, `"6º ano"`, `["EF06LP01"]`) → `main([...])` devolve 0 e a saída padrão contém `"recall@5="`
  - `test_main_recuperacao_grava_saida`: `plano.recuperacao.main(["--db", ..., "--turma", "6º ano", "--texto", "campo jornalístico", "--saida", <tmp>])` devolve 0 e o arquivo contém a chave `"EF06LP01"` com a descrição oficial da fixture; um texto sem casamento devolve 1; turma `"9º ano"` devolve 2
- [ ] **Step 2: Rodar e ver falhar.**
  Run: `python3 -m unittest tests.test_avaliar_recuperacao -v`
  Expected: ERROR com `ModuleNotFoundError: No module named 'plano.avaliar_recuperacao'`
- [ ] **Step 3: Implementar** `plano/avaliar_recuperacao.py`, `Indice.codigos_do_ano` e `main` em `plano/recuperacao.py` conforme o bloco Interfaces.
- [ ] **Step 4: Rodar a suíte.**
  Run: `python3 -m unittest discover -s tests`
  Expected: `OK`
- [ ] **Step 5: Verificar com o banco real** (`data/bncc.sqlite` da Task 1), como observação, sem gabarito: `python3 -m plano.recuperacao --db data/bncc.sqlite --turma "6º ano" --texto "No bimestre vou trabalhar notícia: leitura de jornais, identificar fato e opinião, e no fim a turma escreve uma notícia sobre a escola." --saida <tmp>/cand.json`.
  Expected: saída 0, até 8 linhas, todos os códigos com `EF06`, `EF67` ou `EF69`; o arquivo `cand.json` é aceito por `python3 -m plano.smoke --candidatas` (só conferir o formato, sem rodar o modelo).
- [ ] **Step 6: README.** Nova seção "Recuperação das habilidades": como baixar o `ensino-fundamental.json` do commit fixado (comando e hash da Task 1), importar para `data/bncc.sqlite`, recuperar candidatas (`plano.recuperacao`), e avaliar (`plano.avaliar_recuperacao`, com o formato do arquivo de exemplos e o aviso de que o gabarito precisa vir da professora). Incluir o crédito: "Dados da BNCC: bncc.dev (mantido pela Profy), https://github.com/bncc-dev/bncc-dados, licença CC BY 4.0, versão dados-2026.08."
- [ ] **Step 7: Commit**
  ```bash
  git add plano/avaliar_recuperacao.py plano/recuperacao.py tests/test_avaliar_recuperacao.py README.md
  git commit -m "feat(recuperacao): avaliacao por recall@k e linha de comando das candidatas"
  ```
