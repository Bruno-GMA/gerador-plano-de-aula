# Tela de login Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Trocar o Basic Auth por uma página `/entrar` do próprio Roteirize, com cookie de sessão assinado (30 dias), bloqueio por tentativas e botão "Sair".

**Architecture:** A regra fica em módulos puros testáveis no Vitest (node): `lib/sessao.ts` (assinar e conferir o cookie), `lib/tentativas.ts` (contador por IP), `lib/auth.ts` (configuração, credenciais, `volta` segura, IP do cliente, decisão do proxy e recusa das APIs) e `lib/entrar.ts` (o processamento do `POST /api/entrar`, com relógio e espera injetáveis). `proxy.ts` e as rotas só traduzem essas decisões em `Response`. A página `/entrar` é um componente cliente no visual do `DESIGN.md`.

**Tech Stack:** Next.js 16.4.6 (App Router, `proxy.ts` em runtime Node), React 19, TypeScript, `node:crypto` (HMAC-SHA256, `timingSafeEqual`), Vitest, lucide-react, playwright-core (só no e2e, fora do repo).

**Spec:** `docs/superpowers/specs/2026-12-02-melhorias-futuras-design.md`, seção 1.

## Global Constraints

- Usuário e senha vêm de `APP_USUARIO`/`APP_SENHA`; sem tabela de usuários.
- Cookie `sessao` = `"<expiraMs>.<assinatura>"`, assinatura = HMAC-SHA256 base64url de `"<expiraMs>"` com `APP_SEGREDO_SESSAO`. Atributos: `HttpOnly`, `SameSite=Lax`, `Path=/`, `Max-Age=2592000` (30 dias), `Secure` fora de `NODE_ENV=development`.
- `APP_SEGREDO_SESSAO` precisa de pelo menos 32 caracteres; documentar `openssl rand -base64 48` no `.env.example`.
- Sem `APP_SENHA` em `development`: tudo liberado (como hoje), e `/entrar` redireciona para `/`. Em produção, sem `APP_SENHA` ou sem `APP_SEGREDO_SESSAO` válido: **500 em tudo**. Com `APP_SENHA` definida, o segredo é exigido também em development.
- Textos exatos: `"Usuário ou senha incorretos"` (401), `"Muitas tentativas. Espere alguns minutos."` (429), botões `"Entrar"` e `"Sair"`, rótulos `"Usuário"` e `"Senha"`.
- Força bruta: 5 erros por IP em 15 min → a 6ª tentativa recebe 429; o IP é a **última** entrada do `X-Forwarded-For`; sem o cabeçalho, nenhum bloqueio e cada erro espera 1 s antes de responder. Um acerto zera o contador do IP.
- `volta`: só caminho interno (`/` seguido de algo que não seja `/` nem `\`); qualquer outra coisa vira `/`.
- CSRF: `POST /api/entrar`, `/api/sair`, `/api/gerar` e `/api/avaliar` exigem `Content-Type: application/json` (senão 415).
- Nunca gravar senha nem valor do cookie em log (nada de `console.log` com o corpo).
- Basic Auth some por completo: `verificarBasic` e o cabeçalho `WWW-Authenticate` saem.
- Visual pelo `DESIGN.md` e pela skill `impeccable`. Commits sem `Co-Authored-By` nem rodapé de ferramenta.

## Review Focus

1. **Cookie adulterado com tamanho diferente:** `timingSafeEqual` lança erro com buffers de tamanhos diferentes; a conferência deve devolver `false`, nunca derrubar o proxy. Teste em `verificarSessao` com assinatura truncada e com valor sem ponto.
2. **`volta` maliciosa:** `//evil.com`, `/\evil.com`, `https://evil.com`, `javascript:...`, vazio e `/entrar` (laço) viram `/`. Teste em `voltaSegura`.
3. **`X-Forwarded-For` com espaços ou vazio:** `"1.1.1.1, 2.2.2.2 "` → `"2.2.2.2"`; `""` → `null`. Teste em `ipCliente`.
4. **Expira exatamente agora / no futuro distante adulterado:** `expira <= agora` é inválido; trocar a parte `expira` sem refazer a assinatura é inválido. Teste em `verificarSessao`.
5. **Corpo inválido em `/api/entrar`:** JSON quebrado, campos ausentes ou não-string → 401 e conta como tentativa errada, para não abrir uma via sem limite. Teste em `processarEntrada`.

---

### Task 1: Sessão assinada e contador de tentativas

**Files:**
- Create: `web/lib/sessao.ts`, `web/lib/tentativas.ts`
- Test: `web/tests/sessao.test.ts`, `web/tests/tentativas.test.ts`

**Interfaces:**
- Produces:
  - `SESSAO_COOKIE = "sessao"`, `SESSAO_DURACAO_MS = 30 * 24 * 3600 * 1000`
  - `assinarSessao(expiraMs: number, segredo: string): string`
  - `verificarSessao(valor: string | undefined, segredo: string, agoraMs: number): boolean`
  - `criarLimitador(max = 5, janelaMs = 15 * 60_000): Limitador` com `bloqueado(ip: string, agoraMs: number): boolean`, `registrarErro(ip: string, agoraMs: number): void`, `zerar(ip: string): void`. Guarda instantes de erro por IP e descarta os mais velhos que a janela.

- [ ] **Step 1: Testes que falham.** `sessao.test.ts`: válido (`assinarSessao(agora+1000, S)` confere `true`); expirado (`expira = agora` → `false`); adulterado (troca de `expira` mantendo a assinatura → `false`); outro segredo → `false`; `undefined`, `""`, `"abc"`, `"123."`, assinatura truncada → `false` sem lançar. `tentativas.test.ts`: 5 `registrarErro` → `bloqueado` `true`; 4 → `false`; após `janelaMs + 1` do 1º erro, com 5 erros, `bloqueado` `false`; `zerar` libera; IPs são independentes.
- [ ] **Step 2:** `cd web && npx vitest run tests/sessao.test.ts tests/tentativas.test.ts` → FAIL (módulos inexistentes).
- [ ] **Step 3:** Implementar. `verificarSessao`: separar no último `.`, `expira` precisa ser inteiro positivo `> agoraMs`; comparar assinaturas com `timingSafeEqual` só depois de conferir que os buffers têm o mesmo tamanho.
- [ ] **Step 4:** `npx vitest run` → tudo passa.
- [ ] **Step 5:** `git commit -m "feat(web): cookie de sessao assinado e contador de tentativas de login"`

### Task 2: Decisão de acesso, `/api/entrar`, `/api/sair`, proxy e APIs

**Files:**
- Modify (reescrever): `web/lib/auth.ts`, `web/tests/auth.test.ts`
- Create: `web/lib/entrar.ts`, `web/tests/entrar.test.ts`, `web/app/api/entrar/route.ts`, `web/app/api/sair/route.ts`
- Modify: `web/proxy.ts`, `web/app/api/{gerar,avaliar,modelos}/route.ts`

**Interfaces:**
- Consumes: Task 1.
- Produces (`lib/auth.ts`):
  - `type Env = { APP_USUARIO?: string; APP_SENHA?: string; APP_SEGREDO_SESSAO?: string; NODE_ENV?: string }`
  - `configAuth(env): { modo: "aberto" } | { modo: "sem_config" } | { modo: "fechado"; usuario: string; senha: string; segredo: string }` — `aberto` = development sem `APP_SENHA`; `sem_config` = produção sem senha, ou senha sem segredo de ≥32 caracteres.
  - `credenciaisCorretas(usuario: string, senha: string, esperadoU: string, esperadoS: string): boolean` (sha256 + `timingSafeEqual`, os dois comparados sempre).
  - `voltaSegura(v: string | null | undefined): string`
  - `ipCliente(xff: string | null): string | null`
  - `lerCookie(header: string | null, nome: string): string | undefined`
  - `decidirRota(caminho: string, busca: string, cookie: string | undefined, env, agoraMs): { tipo: "seguir" } | { tipo: "redirecionar"; para: string } | { tipo: "erro"; status: 401 | 500; erro: string }` — públicas: `/entrar`, `/api/entrar`, `/api/sair`. Sem sessão: página → `/entrar?volta=<encodeURIComponent(caminho+busca)>`; `/api/*` → 401 `"Sessão expirada. Entre de novo."`. Com sessão (ou `aberto`) em `/entrar` → redireciona para `/`. `sem_config` → 500 `"Login não configurado no servidor."` em tudo.
  - `recusaApi(req: Request, env = process.env, agoraMs = Date.now()): Response | null` — 500/401 em JSON `{erro}`, 415 `{erro: "Envie JSON."}` se o método for POST sem `application/json`.
  - `cookieSessao(valor: string, env): string` e `cookieApagado(env): string` (cabeçalho `Set-Cookie` com os atributos das Global Constraints).
- Produces (`lib/entrar.ts`): `processarEntrada(corpo: unknown, ip: string | null, env, deps: { agoraMs: number; limitador: Limitador; esperar: (ms: number) => Promise<void> }): Promise<{ status: number; corpo: { ok: true } | { erro: string }; setCookie?: string }>`.

- [ ] **Step 1: Testes que falham.**
  - `auth.test.ts` (substitui o atual): `configAuth` nos quatro casos (dev sem senha, prod sem senha, senha com segredo curto, completo); `credenciaisCorretas` certo/errado/senha com `:` e acentos; `voltaSegura` com os casos do Review Focus 2 e `"/?x=1"` aceito; `ipCliente` (Review Focus 3); `lerCookie("a=1; sessao=x.y", "sessao")` → `"x.y"`; `decidirRota`: `/` sem cookie → `redirecionar` para `/entrar?volta=%2F`; `/api/gerar` sem cookie → `erro` 401; `/` com cookie válido → `seguir`; `/entrar` com cookie válido → `redirecionar` `/`; `/api/entrar` sem cookie → `seguir`; prod sem segredo → `erro` 500; dev sem senha → `seguir` em `/` e `redirecionar` `/` em `/entrar`.
  - `entrar.test.ts` com limitador real, `esperar` espião e `agoraMs` fixo: certo → 200, `setCookie` começa com `"sessao="` e contém `HttpOnly`, `SameSite=Lax`, `Max-Age=2592000`, `Secure` (env de produção); errado → 401 `"Usuário ou senha incorretos"`; 5 erros do mesmo IP e a 6ª (mesmo com a senha certa) → 429 `"Muitas tentativas. Espere alguns minutos."`; 15 min + 1 ms depois → aceita; sem IP: 10 erros nunca dão 429 e `esperar` foi chamado com `1000` em cada um; corpo `null`/`{usuario: 1}` → 401 e conta como erro; `sem_config` → 500; `aberto` → 200 sem `setCookie`.
- [ ] **Step 2:** `npx vitest run` → FAIL nos novos testes.
- [ ] **Step 3:** Implementar `lib/auth.ts` e `lib/entrar.ts` conforme as interfaces.
- [ ] **Step 4: Ligar.** `proxy.ts`: `decidirRota(request.nextUrl.pathname, request.nextUrl.search, request.cookies.get(SESSAO_COOKIE)?.value, process.env, Date.now())` → `NextResponse.next()`, `NextResponse.redirect(new URL(para, request.url))` ou `NextResponse.json({erro}, {status})`; manter o `matcher` atual. Rotas `gerar`, `avaliar`, `modelos` trocam `recusa(...)` por `recusaApi(req)`. `api/entrar/route.ts`: `recusaApi` não se aplica (é pública), mas exige JSON (415); um limitador no escopo do módulo; `ipCliente(req.headers.get("x-forwarded-for"))`; `esperar` = `setTimeout`. `api/sair/route.ts`: exige JSON, responde `{ok: true}` com `cookieApagado`.
- [ ] **Step 5:** `npx tsc --noEmit && npm run lint && npx vitest run && npm run build` → sem erros.
- [ ] **Step 6:** Com `npm run build && APP_USUARIO=prof APP_SENHA=teste APP_SEGREDO_SESSAO=$(openssl rand -base64 48) npm start` (porta 3000), conferir com curl: `GET /` → 307 com `location: /entrar?volta=%2F`; `POST /api/gerar` sem cookie → 401 JSON; `POST /api/entrar` com form-urlencoded → 415; com JSON certo → 200 e `Set-Cookie: sessao=...; ...HttpOnly`; `GET /` com esse cookie → 200; sem `APP_SEGREDO_SESSAO` → 500. (O `/entrar` dá 404 até a Task 3; tudo bem.)
- [ ] **Step 7:** `git commit -m "feat(web): sessao por cookie no lugar do Basic Auth (proxy, /api/entrar, /api/sair)"`

### Task 3: Página `/entrar` e botão "Sair"

**Files:**
- Create: `web/app/entrar/page.tsx`, `web/components/Entrar.tsx`
- Modify: `web/components/Roteirize.tsx` (botão Sair na `.topo`), `web/app/globals.css`

**Interfaces:**
- Consumes: `POST /api/entrar` (`{usuario, senha}` → 200 `{ok}` / 401 / 429 / 500 `{erro}`), `POST /api/sair`, `voltaSegura` da Task 2.
- Produces: página `/entrar?volta=…`.

- [ ] **Step 1: Página.** `app/entrar/page.tsx` (server, `force-dynamic`) lê `searchParams.volta`, aplica `voltaSegura` e renderiza `<Entrar volta={...} />` dentro da mesma barra `.topo` com "Roteirize". `Entrar.tsx` (cliente): `<form>` com `Usuário` (`autoComplete="username"`, `autoFocus`) e `Senha` (`type="password"`, `autoComplete="current-password"`), botão `Entrar` (vira `"Entrando…"` e fica desabilitado durante o envio); erro do servidor em `<p role="alert">`; erro de rede: `"Sem conexão com o servidor. Confira a internet e tente de novo."`; sucesso → `location.assign(volta)`. Sem rótulo flutuante, sem "lembrar de mim" (a sessão já dura 30 dias).
- [ ] **Step 2: Sair.** Na `.topo` do `Roteirize`, um `<button type="button" className="sair">` com ícone `LogOut` do lucide e o texto `Sair`, alinhado à direita, desabilitado enquanto gera; `POST /api/sair` com `Content-Type: application/json` e corpo `{}` e depois `location.assign("/entrar")`. Em modo `aberto` (dev sem senha) o botão aparece igual; `/entrar` volta para `/`, o que é aceitável.
- [ ] **Step 3: Visual pela skill `impeccable`** (polish na superfície): o cartão de entrada segue o `DESIGN.md` (borda 2px em tinta, rótulos em condensada caixa alta, botão principal amarelo, foco amarelo), centrado na mesa, sem sombra (sombra é só do cartão do plano). Capturar 1440 e 390px: vazio, erro, 429.
- [ ] **Step 4:** `npx tsc --noEmit && npm run lint && npx vitest run && npm run build` → sem erros.
- [ ] **Step 5: Ponta a ponta** (playwright-core no tmp do job, `npm start` com as três variáveis e `LLAMA_URL` do `scripts/llama_falso.py`, `LOGS_DB=data/logs-dev.sqlite`): abrir `/` → cai em `/entrar?volta=%2F`; senha errada → `"Usuário ou senha incorretos"`; certa → volta para `/`; gerar um plano semanal até `pronta`; `Sair` → `/entrar`; `/` de novo → `/entrar`. Com `X-Forwarded-For: 9.9.9.9` em 6 tentativas erradas → a 6ª mostra `"Muitas tentativas. Espere alguns minutos."`.
- [ ] **Step 6:** `git commit -m "feat(web): pagina /entrar e botao Sair"`

### Task 4: Documentação

**Files:**
- Modify: `.env.example`, `README.md` (seção do front), `docs/superpowers/specs/2026-12-02-front-nextjs-design.md` (seção Autenticação, configuração e "Minhas decisões"), `docs/superpowers/specs/2026-12-02-melhorias-futuras-design.md` (seção 1: implementado em 2026-12-07; itens de deploy pendentes), `CLAUDE.md` §4 (o Basic Auth do Easypanel sai; o app tem login próprio por cookie) e `DESIGN.md` (componente da tela de entrada).

- [ ] **Step 1:** `.env.example`: `APP_SEGREDO_SESSAO=` com o comentário "≥ 32 caracteres; gere com `openssl rand -base64 48`; trocar derruba todas as sessões". Tirar "as mesmas credenciais do Basic Auth do Easypanel".
- [ ] **Step 2:** README e specs: login por cookie, 30 dias, bloqueio, e no deploy: **retirar o Basic Auth da aba Security do Easypanel** e **conferir se o Traefik manda `X-Forwarded-For`** (spec: "Conferir no deploy"). O cookie `Secure` exige HTTPS fora de `localhost`.
- [ ] **Step 3:** `git commit -m "docs: tela de login (sessao por cookie) no lugar do Basic Auth"`
