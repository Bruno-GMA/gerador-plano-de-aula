# Front Next.js — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** uma página Next.js em que a professora gera o plano (com streaming), copia cada campo e avalia o resultado,
com o pipeline Python existente fazendo a geração e o log.

**Architecture:** o Python ganha um modo `--stream-json` (eventos NDJSON no stdout, texto pelo stdin). O Next.js
(`web/`) inicia esse processo numa rota de API e repassa o stream; a tela lê o JSON parcial para pintar os campos. O
Node nunca abre os SQLite; a avaliação também passa pelo Python (`plano.logs avaliar`).

**Tech Stack:** Python 3 (stdlib, pytest); Next.js App Router + TypeScript + React, lucide-react, Vitest.

**Spec:** `docs/superpowers/specs/2026-12-02-front-nextjs-design.md`

## Global Constraints

- O texto da professora nunca vai para a linha de comando de um processo nem para `console.*`/stderr do Next.js (§7).
- Todas as rotas (página e API) exigem Basic Auth `APP_USUARIO`/`APP_SENHA`; comparação em tempo constante.
- Sem `APP_SENHA`: tudo responde 500, exceto com `NODE_ENV=development`, em que a autenticação é dispensada.
- O Node nunca abre `bncc.sqlite` nem `logs.sqlite`.
- Uma geração por vez; uma segunda responde 409.
- Copiar habilidade = só o código; copiar campo = só o texto, sem rótulo. Botões só ativos no `fim` com `status: "ok"`.
- Ícones `Copy` → `Check` por ~2 s (lucide-react). Textos de interface em português.
- Crédito no rodapé: "Habilidades da BNCC: bncc.dev (mantido pela Profy)" com link para https://github.com/bncc-dev/bncc-dados.
- Commits sem `Co-Authored-By` nem rodapé de IA (preferência do autor).
- UI feita pela skill `impeccable` (preferência do autor).
- Versão do Next.js: a estável atual, conferida no `npm view next version`. A partir do Next 16 o arquivo de
  interceptação é `proxy.ts` em vez de `middleware.ts`; usar o que a versão instalada documentar.

## Review Focus

1. **O Python morre sem `fim`** (banco ausente, dois `llama-server`, exceção) → a tela recebe um `fim` com
   `erro_servidor` e `log_id: null` em vez de travar em "escrevendo…"; a trava 409 é solta. Teste na Task 4.
2. **Texto com aspas, quebras de linha e acentos** no stream e no stdin → chega íntegro ao Python e os campos parciais
   aparecem certos. Testes nas Tasks 2 e 3.
3. **Uma segunda geração enquanto a primeira roda** → 409, e depois do fim da primeira uma nova é aceita. Teste na Task 4.
4. **Sem credencial ou credencial errada** em `/api/gerar` e `/api/avaliar` → 401 com `WWW-Authenticate`. Teste na Task 5.
5. **Avaliação incompleta** (sem usável ou dificuldade fora de 1–5) → 400, sem chamar o Python. Teste na Task 4.

---

### Task 1: callbacks de stream no pipeline Python

**Files:**
- Modify: `plano/llama.py` (`chat_stream`)
- Modify: `plano/pipeline.py` (`Config`, `gerar`)
- Test: `tests/test_llama.py`, `tests/test_pipeline.py`

**Interfaces:**
- Produces:
  - `chat_stream(url: str, body: dict, timeout: float = 600, ao_trecho: Callable[[str], None] | None = None) -> Resposta`,
    que chama `ao_trecho(texto)` para cada delta de conteúdo;
  - `Config.host: str | None = None`. Quando o valor não é `None`, substitui `socket.gethostname()` na coluna `host`;
  - `gerar(entrada, cfg, ao_evento: Callable[[dict], None] | None = None) -> Resultado`, que emite
    `{"tipo": "candidatas", "habilidades": [{"codigo", "descricao_oficial"}]}` depois da recuperação (antes do
    `props`) e `{"tipo": "trecho", "texto": str}` para cada delta. Não emite `fim`, que é responsabilidade da CLI.

- [ ] **Step 1: testes que falham**
  - `test_chat_stream_chama_ao_trecho_em_ordem`: com `trechos_de_conteudo('{"a": "olá"}', partes=3)`, a lista
    recebida por `ao_trecho` junta para `'{"a": "olá"}'` e tem 3 itens.
  - `test_gerar_emite_candidatas_e_trechos`: com o servidor falso do `test_pipeline.py`, os eventos são
    `candidatas` primeiro (os códigos iguais a `candidate_codes` do log), depois `trecho`s cujo texto junto é igual
    ao `output_json` gravado.
  - `test_gerar_sem_candidatas_nao_emite_eventos`: com texto sem candidatas, nenhum evento é emitido e o status é
    `sem_candidatas`.
  - `test_config_host_sobrescreve_hostname`: `Config(..., host="vps-x")` grava `host = "vps-x"`.
- [ ] **Step 2:** `python3 -m pytest tests/test_llama.py tests/test_pipeline.py -q` → FAIL nos 4.
- [ ] **Step 3:** implementar. Uma exceção levantada dentro de `ao_trecho` propaga: não é engolida.
- [ ] **Step 4:** `python3 -m pytest -q` → tudo passa.
- [ ] **Step 5:** commit `feat(pipeline): callbacks de trecho e candidatas para o stream da tela`.

### Task 2: modo `--stream-json` e flags de host no `plano.gerar`

**Files:**
- Modify: `plano/gerar.py`
- Test: `tests/test_gerar.py`

**Interfaces:**
- Consumes: `gerar(..., ao_evento=...)` e `Config.host` (Task 1).
- Produces: a CLI `python3 -m plano.gerar --stream-json --texto-stdin --template T --turma X (--etapa E | --periodo P)
  [--url U --bncc-db B --logs-db L --proc-root R --build-info F --bench-lock K --host H]`. As regras:
  - `--texto` e `--texto-stdin` são mutuamente exclusivos e um dos dois é obrigatório. O stdin é lido inteiro, em
    UTF-8.
  - Com `--stream-json`, o stdout tem um JSON por linha (`ensure_ascii=False`, `flush` a cada linha): os eventos da
    Task 1 e, por último, `{"tipo":"fim","status","log_id","plano","erro","avisos"}`.
  - Em `EntradaInvalida` ou erro de banco, também sai um `fim`, com `status` igual a `"entrada_invalida"` ou
    `"erro_servidor"`, `log_id: null` e `plano: null`. A mensagem de erro não inclui o texto.
  - Os códigos de saída não mudam.
  - Sem `--stream-json`, a saída continua a mesma de hoje.

- [ ] **Step 1: testes que falham**
  - `test_stream_json_emite_ndjson_e_fim`: roda `main([...,"--stream-json","--texto-stdin"])` com o stdin simulado
    contendo `'Leitura de "notícia"\ncom aspas e acentos'`. Cada linha do stdout passa no `json.loads`, a última tem
    `tipo == "fim"` e `status == "ok"`, e o `input_text` gravado no log é igual ao texto exato.
  - `test_stream_json_entrada_invalida_emite_fim`: com uma turma inválida, a última linha é
    `{"tipo":"fim","status":"entrada_invalida","log_id":null,...}` e o retorno é 2.
  - `test_flags_de_host_chegam_ao_config`: `--host vps-x --proc-root /x --bench-lock /y` → o `Config` recebido por
    `_config_do_host` tem esses valores.
  - `test_texto_e_texto_stdin_exclusivos`: passar os dois dá `SystemExit` (erro do argparse).
- [ ] **Step 2:** `python3 -m pytest tests/test_gerar.py -q` → FAIL.
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** `python3 -m pytest -q` → tudo passa.
- [ ] **Step 5:** commit `feat(gerar): modo --stream-json com texto pelo stdin e caminhos do host por flag`.

### Task 3: projeto `web/`, modelos de plano e leitor de JSON parcial

**Files:**
- Create: `web/` (`create-next-app` com TypeScript, App Router, ESLint, sem Tailwind; o estilo é decidido na
  Task 6), `web/vitest.config.ts`
- Create: `web/lib/templates.ts`, `web/lib/parcial.ts`
- Test: `web/tests/templates.test.ts`, `web/tests/parcial.test.ts`
- Modify: `.gitignore` (`web/node_modules`, `web/.next`)

**Interfaces:**
- Produces:
  - `type ModeloPlano`, com os campos:
    - `nome: string` (nome do arquivo sem `.schema.json`) e `id: string`;
    - `tipo: string`, `turmas: string[]`, `etapas?: string[]` e `entradas: ("turma"|"etapa"|"periodo")[]`;
    - `rotuloTexto: string`, vindo de `prompt_texto_livre`;
    - `campos: {campo: string; rotulo: string}[]`, com os campos de texto na ordem do schema, sem `habilidades`;
    - `rotuloHabilidades: string`.
  - `carregarModelos(dir: string): ModeloPlano[]`, que lê `schemas/*.schema.json` que tenham `x-template` (só no
    servidor).
  - `parseParcial(texto: string): unknown | null`: fecha strings, arrays e objetos abertos e descarta um token
    incompleto no fim (chave sem valor, número ou literal pela metade). Devolve `null` se nem assim o texto for
    lido.
  - `extrairParcial(obj: unknown, modelo: ModeloPlano): {habilidades: string[]; campos: Record<string, string>}`.

- [ ] **Step 1:** `npx create-next-app@<versão estável conferida> web --ts --app --eslint --no-tailwind --no-src-dir --use-npm`;
  `npm i lucide-react`; `npm i -D vitest`; script `"test": "vitest run"`.
- [ ] **Step 2: testes que falham**
  - `carregarModelos("../schemas")`:
    - devolve `plano-unidade-neopolis` (etapas `["1º bimestre", …, "4º bimestre"]`, 6 campos começando por
      `especificacoes`/`Especificações`) e `plano-semanal-penedo` (`entradas` `["turma","periodo"]`, campos
      `desdobramentos` e `resultado_avaliacao`);
    - `rotuloTexto` igual a "Como pensei o bimestre" e "Como pensei a semana".
  - `parseParcial`:
    - `'{"habilidades": ["EF06LP01", "EF0'` → `{habilidades: ["EF06LP01", "EF0"]}`;
    - `'{"a": "linha\\nnova \\"x'` → `{a: 'linha\nnova "x'}`;
    - `'{"a": "x", "b'` → `{a: "x"}`;
    - `'{"a": "x", "b": '` → `{a: "x"}`;
    - um escape cortado no fim (`'{"a": "x\\'`) → `{a: "x"}`;
    - `''` → `null`.
  - `extrairParcial` ignora campos que não estão no modelo e valores que não são string.
- [ ] **Step 3:** `cd web && npm test` → FAIL.
- [ ] **Step 4:** implementar.
- [ ] **Step 5:** `npm test` → PASS; `npm run lint` → sem erros.
- [ ] **Step 6:** commit `feat(web): projeto Next.js, modelos de plano a partir dos schemas e leitor de JSON parcial`.

### Task 4: rotas `/api/gerar` e `/api/avaliar`

**Files:**
- Create: `web/lib/config.ts`, `web/lib/gerador.ts`, `web/lib/validar.ts`
- Create: `web/app/api/gerar/route.ts`, `web/app/api/avaliar/route.ts`, `web/app/api/modelos/route.ts`
- Create: `web/tests/fake-python.mjs` (finge o `plano.gerar` e o `plano.logs`)
- Test: `web/tests/gerador.test.ts`, `web/tests/validar.test.ts`
- Create: `.env.example` (na raiz)

**Interfaces:**
- Consumes: a CLI da Task 2; `carregarModelos` (Task 3).
- Produces:
  - `config(): Config`, lido do `process.env`, com os campos:
    - `python` (padrão `python3`) e `raizApp` (padrão `..`), que é o diretório onde o Python roda com
      `-m plano.gerar`;
    - `llamaUrl`, `bnccDb`, `logsDb`, `procRoot`, `buildInfo`, `benchLock`, `host?`, `usuario?` e `senha?`.
  - `validarGeracao(body: unknown, modelos: ModeloPlano[]): {ok: true; entrada: EntradaGeracao} | {ok: false; erro: string}`.
    O tipo é `EntradaGeracao = {template; turma; etapa?; periodo?; texto}`. Exige:
    - o modelo conhecido;
    - a turma na lista do modelo;
    - a etapa na lista do modelo (no plano de Unidade) ou o período não vazio (no semanal);
    - o texto não vazio, com até 4000 caracteres.
  - `validarAvaliacao(body: unknown): {ok: true; ...} | {ok: false; erro}`: `log_id` inteiro maior que 0, `usable`
    booleano, `difficulty` inteiro de 1 a 5, `comment` string opcional com até 1000 caracteres.
  - `iniciarGeracao(entrada: EntradaGeracao, cfg: Config): ReadableStream<Uint8Array> | null`:
    - devolve `null` se já houver uma geração em curso, e a rota responde 409;
    - o stream repassa as linhas NDJSON do processo. Se o processo fechar sem uma linha `fim`, o stream acrescenta
      `{"tipo":"fim","status":"erro_servidor","log_id":null,"plano":null,"erro":"O gerador parou inesperadamente."}`;
    - a trava é solta no `close` do processo, não no cancelamento do stream: se a aba fechar, o processo continua;
    - o stderr do processo vai para o `console.error` truncado em 500 caracteres. O texto nunca aparece nele, porque
      só chega pelo stdin.
  - `registrarAvaliacao(dados, cfg): Promise<{ok: boolean; erro?: string}>`, que roda
    `python -m plano.logs avaliar --db <logsDb> --id N --usavel sim|nao --dificuldade D [--comentario C]` com
    `execFile`.
  - As rotas:
    - `POST /api/gerar`: 400 se a entrada for inválida; 409 se houver geração em curso; 200 com
      `Content-Type: application/x-ndjson` no caso normal;
    - `POST /api/avaliar`: 400, 500 ou 200 com `{ok: true}`;
    - `GET /api/modelos`: devolve os `ModeloPlano`s para a página;
    - `export const runtime = "nodejs"` e `dynamic = "force-dynamic"` nas rotas.

- [ ] **Step 1: testes que falham**, com `PYTHON` apontando para `node web/tests/fake-python.mjs`. O fake escolhe o
  comportamento pelo valor de `--template` (`ok`, `morre`, `lento`):
  - `ok`: o stream tem `candidatas`, `trecho` e `fim/ok`; o fake confirma (escrevendo num arquivo temporário) que
    leu do stdin o texto exato com aspas e `\n`;
  - `morre` (sai com código 3 sem `fim`): a última linha é o `fim` sintético com `erro_servidor`, e uma nova
    geração é aceita depois;
  - `lento`: uma segunda chamada a `iniciarGeracao` durante a primeira devolve `null`, e depois do fim da primeira
    volta a aceitar;
  - nos argumentos recebidos pelo fake não aparece o texto;
  - `validarGeracao` rejeita: modelo desconhecido; "8º ano"; período ausente no semanal; etapa fora da lista;
    texto só com espaços;
  - `validarAvaliacao` rejeita: dificuldade 0 e 6; `usable` ausente; `log_id` igual a `"1"` (string).
- [ ] **Step 2:** `npm test` → FAIL.
- [ ] **Step 3:** implementar. A trava é uma variável de módulo em `gerador.ts`. A geração usa `spawn` com
  `stdio: ["pipe","pipe","pipe"]`, escreve o texto no stdin e o fecha.
- [ ] **Step 4:** `npm test` → PASS.
- [ ] **Step 5:** escrever o `.env.example` com todas as variáveis de `config()`, comentadas, e os padrões de
  desenvolvimento.
- [ ] **Step 6:** commit `feat(web): rotas de geração em stream e de avaliação chamando o pipeline Python`.

### Task 5: autenticação Basic

**Files:**
- Create: `web/lib/auth.ts`, `web/middleware.ts` (ou `web/proxy.ts`, conforme a versão)
- Test: `web/tests/auth.test.ts`

**Interfaces:**
- Produces:
  - `verificarBasic(header: string | null, usuario: string, senha: string): boolean`, com comparação em tempo
    constante, feita à mão para funcionar em qualquer runtime;
  - `decidirAcesso(header, env: {APP_USUARIO?, APP_SENHA?, NODE_ENV?}): "ok" | "nao_autorizado" | "sem_config"`;
  - o middleware ou proxy responde 401 com `WWW-Authenticate: Basic realm="gerador", charset="UTF-8"` ou 500
    (`sem_config`). O `matcher` cobre tudo, exceto `_next/static` e `favicon.ico`.

- [ ] **Step 1: testes que falham**
  - a credencial certa dá `ok`;
  - senha errada, header ausente, base64 inválido ou sem `:` dão `nao_autorizado`;
  - uma senha com `:` funciona (o primeiro `:` separa usuário e senha);
  - sem `APP_SENHA` e com `NODE_ENV=production` dá `sem_config`;
  - sem `APP_SENHA` e com `NODE_ENV=development` dá `ok`.
- [ ] **Step 2:** `npm test` → FAIL. **Step 3:** implementar. **Step 4:** `npm test` → PASS.
- [ ] **Step 5:** commit `feat(web): basic auth em todas as rotas`.

### Task 6: a página (skill impeccable)

**Files:**
- Create/Modify: `web/app/page.tsx`, `web/app/layout.tsx`, `web/app/globals.css`, `web/components/*`
- Test: `web/tests/estado.test.ts`

**Interfaces:**
- Consumes: `GET /api/modelos`, `POST /api/gerar` (NDJSON), `POST /api/avaliar`, `parseParcial` e `extrairParcial`.
- Produces: `reduzirEvento(estado: EstadoGeracao, evento: EventoGerar): EstadoGeracao`, um reducer puro com as fases
  `"ociosa" | "recuperando" | "escrevendo" | "pronta" | "falhou"`. Ele junta o texto dos `trecho`s, guarda as
  `candidatas` (código → descrição) e, no `fim`, troca o parcial pelo `plano` final.

- [ ] **Step 1:** invocar a skill `impeccable` com a spec (seção "A tela") e as restrições globais. O desenho é
  desktop primeiro, sóbrio e legível ao lado de outra aba.
- [ ] **Step 2: testes que falham** de `reduzirEvento`:
  - `candidatas` → fase `recuperando` com a descrição disponível;
  - o primeiro `trecho` → `escrevendo`;
  - `fim/ok` → `pronta`, com o plano final;
  - `fim/sem_candidatas` → `falhou`, com a mensagem "Descreva um pouco mais a aula: gênero textual, atividades.";
  - `fim/erro_servidor` e `fim/saida_invalida` → `falhou`, com a mensagem "Não foi possível gerar o plano. Tente de
    novo.".
- [ ] **Step 3:** implementar o reducer e a página:
  - o formulário vem de `ModeloPlano` e tem o aviso fixo "Não escreva nomes de alunos.";
  - os campos crescem durante o stream;
  - os botões de copiar (`navigator.clipboard.writeText`, ícone `Copy`/`Check`) só ficam ativos em `pronta`;
  - a avaliação (sim/não, 1–5, comentário) só aparece em `pronta` com `log_id`, agradece e trava depois de enviada;
  - o contador de tempo decorrido aparece durante a geração;
  - o 409 vira a mensagem "Já existe um plano sendo gerado. Aguarde terminar.";
  - o crédito do bncc-dados fica no rodapé.
- [ ] **Step 4:** `npm test && npm run lint && npm run build` → tudo passa.
- [ ] **Step 5:** commit `feat(web): página de geração com cópia por campo e avaliação`.

### Task 7: ponta a ponta local e documentação

**Files:**
- Create: `scripts/dev-web.sh` (sobe o `tests/fake_llama_server.py` com um plano fixo e o `next dev`, com os bancos
  em `data/`)
- Modify: `README.md` (seção "Front"), `CLAUDE.md` §7 e §11 (crédito feito; front implementado)

- [ ] **Step 1:** escrever o `scripts/dev-web.sh`, que tem um modo `--fake`. O servidor falso usa um JSON válido do
  plano semanal, com códigos que a recuperação devolve para um texto de exemplo.
- [ ] **Step 2:** rodar o script e, no navegador, fazer: gerar → ver os campos crescendo → copiar um campo (o ícone
  vira check) → avaliar. Depois, `python3 -m plano.logs exportar` deve mostrar a linha com `usable` e `difficulty`
  preenchidos.
- [ ] **Step 3:** atualizar o README (como rodar localmente, as variáveis e o crédito) e o CLAUDE.md.
- [ ] **Step 4:** `python3 -m pytest -q && (cd web && npm test && npm run build)` → tudo passa.
- [ ] **Step 5:** commit `docs: front no README, script de desenvolvimento com servidor falso`.
