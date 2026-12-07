# Calendário do período (plano semanal) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Trocar o campo de texto "Período" do plano semanal por dois `<input type="date">` (Início e Fim), com o fim preenchido sozinho na sexta da semana, e continuar mandando ao servidor o texto `dd/mm a dd/mm`.

**Architecture:** Toda a regra de datas fica num módulo puro, `web/lib/periodo.ts`, testado no Vitest (ambiente node, sem DOM). O `Formulario` guarda um objeto `Periodo` em vez de uma string e só chama as funções do módulo. O `Roteirize` converte o `Periodo` em texto na hora de enviar e de mostrar a célula do cartão. Python, log, `validar.ts` e a rota `/api/gerar` não mudam.

**Tech Stack:** Next.js 16 (App Router), React 19, TypeScript, Vitest, lucide-react.

**Spec:** `docs/superpowers/specs/2026-12-02-melhorias-futuras-design.md`, seção 4.

## Global Constraints

- Datas internas no formato do `input type="date"`: `"AAAA-MM-DD"`; `""` quando vazio ou incompleto.
- Texto enviado ao servidor: `dd/mm a dd/mm` (ex.: `"30/11 a 04/12"`, `"28/12 a 02/01"`). `validar.ts` (até 60 caracteres, sem controle) não muda.
- Mensagens exatas: erro `"O fim é antes do início"`; aviso (não bloqueia, mais de 14 dias) `"O plano semanal costuma cobrir uma semana."`.
- Rótulos exatos: `"Início"` e `"Fim"`, sob o rótulo do grupo `"Período"`.
- Os dois campos começam vazios. O plano de Unidade não muda.
- Sem dependências novas. Visual pelo `DESIGN.md` e pela skill `impeccable` (borda de 2px em tinta, como os inputs atuais).
- Commits sem `Co-Authored-By` nem rodapé de ferramenta (memória do autor).

## Review Focus

1. **Fuso horário:** `new Date("2026-12-04")` é UTC e, em `America/Sao_Paulo`, cai no dia anterior. Toda conta de dia da semana e de diferença de dias deve ser feita em UTC (`Date.UTC` + `getUTCDay`). Teste: `sextaDaSemana` roda com `process.env.TZ` irrelevante porque só usa UTC; o teste fixa os casos de segunda a domingo.
2. **Apagar o início:** com o fim ainda automático, apagar o início apaga o fim; com o fim manual, o fim fica. Teste em `mudarInicio`.
3. **Apagar o fim à mão:** volta a ser automático (`fimManual: false`), para que o próximo início o preencha. Teste em `mudarFim`.
4. **Trocar de modelo e voltar:** `padroes()` zera o período (vazio, automático). Coberto pelo tipo: `padroes` usa `PERIODO_VAZIO`.
5. **Fim antes do início ou incompleto:** o botão Gerar fica desabilitado (`periodoTexto` devolve `""`). Teste em `periodoTexto`.

---

### Task 1: Módulo puro `lib/periodo.ts`

**Files:**
- Create: `web/lib/periodo.ts`
- Test: `web/tests/periodo.test.ts`

**Interfaces:**
- Produces:
  - `type Periodo = { inicio: string; fim: string; fimManual: boolean }`
  - `const PERIODO_VAZIO: Periodo` = `{ inicio: "", fim: "", fimManual: false }`
  - `sextaDaSemana(iso: string): string`: segunda a sexta → a sexta da mesma semana; sábado e domingo → a sexta seguinte.
  - `formatarPeriodo(inicio: string, fim: string): string` → `"dd/mm a dd/mm"`.
  - `mudarInicio(p: Periodo, inicio: string): Periodo`: se `!p.fimManual`, `fim = inicio ? sextaDaSemana(inicio) : ""`; se manual, o fim fica.
  - `mudarFim(p: Periodo, fim: string): Periodo` → `{ ...p, fim, fimManual: fim !== "" }`.
  - `checarPeriodo(p: Periodo): { erro?: string; aviso?: string }`: só olha quando os dois estão preenchidos; `erro` se fim < início; `aviso` se `fim - inicio > 14` dias.
  - `periodoTexto(p: Periodo): string`: `""` se faltar data ou houver `erro`; senão `formatarPeriodo`.

- [ ] **Step 1: Escrever os testes que falham** em `web/tests/periodo.test.ts`:

```ts
import { describe, expect, it } from "vitest";
import { PERIODO_VAZIO, checarPeriodo, formatarPeriodo, mudarFim, mudarInicio, periodoTexto, sextaDaSemana } from "@/lib/periodo";

describe("sextaDaSemana", () => {
  it.each([
    ["2026-11-30", "2026-12-04"], // segunda
    ["2026-12-01", "2026-12-04"], ["2026-12-02", "2026-12-04"], ["2026-12-03", "2026-12-04"],
    ["2026-12-04", "2026-12-04"], // sexta
    ["2026-12-05", "2026-12-11"], // sábado
    ["2026-12-06", "2026-12-11"], // domingo
    ["2026-12-28", "2027-01-01"], // virada do ano
  ])("%s → %s", (d, sexta) => expect(sextaDaSemana(d)).toBe(sexta));
});

describe("formatarPeriodo", () => {
  it("mesma semana", () => expect(formatarPeriodo("2026-11-30", "2026-12-04")).toBe("30/11 a 04/12"));
  it("virada do ano", () => expect(formatarPeriodo("2026-12-28", "2027-01-02")).toBe("28/12 a 02/01"));
});

describe("mudarInicio / mudarFim", () => {
  it("preenche o fim sozinho", () =>
    expect(mudarInicio(PERIODO_VAZIO, "2026-12-01")).toEqual({ inicio: "2026-12-01", fim: "2026-12-04", fimManual: false }));
  it("recalcula o fim automático", () =>
    expect(mudarInicio(mudarInicio(PERIODO_VAZIO, "2026-12-01"), "2026-12-07").fim).toBe("2026-12-11"));
  it("não sobrescreve o fim manual", () => {
    const p = mudarFim(mudarInicio(PERIODO_VAZIO, "2026-12-01"), "2026-12-03");
    expect(mudarInicio(p, "2026-12-07")).toEqual({ inicio: "2026-12-07", fim: "2026-12-03", fimManual: true });
  });
  it("apagar o início apaga o fim automático", () =>
    expect(mudarInicio(mudarInicio(PERIODO_VAZIO, "2026-12-01"), "")).toEqual(PERIODO_VAZIO));
  it("apagar o fim volta ao automático", () => {
    const p = mudarFim(mudarFim(mudarInicio(PERIODO_VAZIO, "2026-12-01"), "2026-12-03"), "");
    expect(p.fimManual).toBe(false);
    expect(mudarInicio(p, "2026-12-07").fim).toBe("2026-12-11");
  });
});

describe("checarPeriodo / periodoTexto", () => {
  const p = (inicio: string, fim: string) => ({ inicio, fim, fimManual: true });
  it("fim antes do início", () => {
    expect(checarPeriodo(p("2026-12-04", "2026-12-01"))).toEqual({ erro: "O fim é antes do início" });
    expect(periodoTexto(p("2026-12-04", "2026-12-01"))).toBe("");
  });
  it("mesmo dia vale", () => expect(periodoTexto(p("2026-12-04", "2026-12-04"))).toBe("04/12 a 04/12"));
  it("14 dias sem aviso, 15 com aviso", () => {
    expect(checarPeriodo(p("2026-12-01", "2026-12-15"))).toEqual({});
    expect(checarPeriodo(p("2026-12-01", "2026-12-16"))).toEqual({ aviso: "O plano semanal costuma cobrir uma semana." });
    expect(periodoTexto(p("2026-12-01", "2026-12-16"))).toBe("01/12 a 16/12");
  });
  it("incompleto não gera texto", () => {
    expect(periodoTexto(p("2026-12-01", ""))).toBe("");
    expect(checarPeriodo(p("", ""))).toEqual({});
  });
});
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `cd web && npx vitest run tests/periodo.test.ts`
Expected: FAIL (`Cannot find module '@/lib/periodo'` ou equivalente).

- [ ] **Step 3: Implementar `web/lib/periodo.ts`** com as assinaturas do bloco Interfaces. Converter `"AAAA-MM-DD"` com `Date.UTC(a, m - 1, d)` e usar só `getUTC*` (Review Focus 1). Comparar datas pela string ISO (ordem lexicográfica = cronológica). Diferença em dias = `(utc(fim) - utc(inicio)) / 86_400_000`.

- [ ] **Step 4: Rodar e ver passar**

Run: `cd web && npx vitest run`
Expected: todos os testes passam (os 63 antigos + os novos).

- [ ] **Step 5: Commit**

```bash
git add web/lib/periodo.ts web/tests/periodo.test.ts
git commit -m "feat(web): regras de data do periodo semanal (sexta da semana, formato dd/mm a dd/mm)"
```

### Task 2: Campos de data no formulário

**Files:**
- Modify: `web/components/Formulario.tsx` (tipo `DadosFormulario`, cálculo de `pronto`, bloco do período)
- Modify: `web/components/Roteirize.tsx` (`padroes`, corpo do `fetch`, célula "Período")
- Modify: `web/app/globals.css` (estilo dos inputs de data e do grupo)

**Interfaces:**
- Consumes: tudo da Task 1.
- Produces: `DadosFormulario.periodo: Periodo` (antes era `string`).

- [ ] **Step 1: Trocar o tipo.** Em `DadosFormulario`, `periodo: Periodo`. Em `padroes()`, `periodo: PERIODO_VAZIO`. No `gerar()`, `corpo.periodo = periodoTexto(dados.periodo)`. Na célula do cartão, `["Período", periodoTexto(dados.periodo)]`. No `Formulario`, `pronto` exige `periodoTexto(dados.periodo) !== ""` quando o modelo tem `"periodo"`.

- [ ] **Step 2: Trocar o campo.** No lugar do `<label className="campo">` do período, um `<fieldset className="periodo">` com `<legend>Período</legend>` e dois `<label className="campo">` ("Início", "Fim") com `<input type="date">`:
  - Início: `value={dados.periodo.inicio}`, `onChange` → `mudarInicio`.
  - Fim: `value={dados.periodo.fim}`, `min={dados.periodo.inicio || undefined}`, `onChange` → `mudarFim`, `aria-invalid` quando houver `erro`, `aria-describedby` apontando para a mensagem.
  - Ambos `disabled={ocupado}`.
  - Abaixo: `erro` em `<p role="alert" className="erro-campo">`; `aviso` em `<p className="nota">`.
  - O fieldset ocupa a linha inteira da grade `.linha` (`grid-column: 1 / -1`), com Início e Fim lado a lado; a Turma fica sozinha na linha de cima.

- [ ] **Step 3: CSS.** Incluir `input[type="date"]` nas mesmas regras de `input:not([type])` (borda, hover, disabled). O `legend` do grupo usa o mesmo estilo de rótulo de `.campo > span` (a regra da linha 39 já pega `legend`; conferir que o tamanho e a cor batem com "Turma"). Mensagem de erro sem cor nova: seguir o `DESIGN.md`.

- [ ] **Step 4: Verificar tipos, lint, testes e build**

Run: `cd web && npx tsc --noEmit && npm run lint && npx vitest run && npm run build`
Expected: sem erros; build conclui.

- [ ] **Step 5: Passar a mudança visual pela skill `impeccable`** (memória do autor: UI sempre por ela). Subir `scripts/dev-web.sh --fake`, capturar o formulário semanal em 1440px e 390px (vazio, preenchido, com erro, com aviso) e corrigir o que a revisão apontar dentro do `DESIGN.md`. O ícone nativo do calendário fica, a menos que destoe (aí `CalendarDays` do lucide).

- [ ] **Step 6: Ponta a ponta** com `scripts/dev-web.sh --fake` e Chromium headless (playwright-core no tmp do job): escolher o modelo semanal, preencher Início `2026-12-07`, conferir Fim `2026-12-11`, escrever o texto, gerar e esperar o `fim`. Conferir no log:

Run: `sqlite3 data/logs-dev.sqlite "select periodo from geracao order by id desc limit 1"`
Expected: `07/12 a 11/12`

- [ ] **Step 7: Commit**

```bash
git add web/components/Formulario.tsx web/components/Roteirize.tsx web/app/globals.css
git commit -m "feat(web): periodo do plano semanal com calendario (inicio e fim)"
```

### Task 3: Documentação

**Files:**
- Modify: `docs/superpowers/specs/2026-12-02-melhorias-futuras-design.md` (marcar a seção 4 como implementada, com a data)
- Modify: `docs/superpowers/specs/2026-12-02-front-nextjs-design.md` e `DESIGN.md`, onde descrevem o período como texto livre

- [ ] **Step 1:** Procurar menções: `grep -rn "Período\|periodo" docs/superpowers/specs/2026-12-02-front-nextjs-design.md DESIGN.md PRODUCT.md`. Atualizar só o que descreve o campo.
- [ ] **Step 2: Commit**

```bash
git add docs DESIGN.md
git commit -m "docs: calendario do periodo implementado"
```
