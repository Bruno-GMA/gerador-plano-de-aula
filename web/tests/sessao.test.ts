import { describe, expect, it } from "vitest";
import { assinarSessao, verificarSessao, SESSAO_COOKIE, SESSAO_DURACAO_MS } from "@/lib/sessao";

const S = "segredo-de-teste";
const agora = 1_700_000_000_000;

describe("sessão assinada", () => {
  it("constantes", () => {
    expect(SESSAO_COOKIE).toBe("sessao");
    expect(SESSAO_DURACAO_MS).toBe(30 * 24 * 3600 * 1000);
  });
  it("aceita cookie válido", () => {
    expect(verificarSessao(assinarSessao(agora + 1000, S), S, agora)).toBe(true);
  });
  it("recusa expirado", () => {
    expect(verificarSessao(assinarSessao(agora, S), S, agora)).toBe(false);
  });
  it("recusa expira adulterado", () => {
    const [, assinatura] = assinarSessao(agora + 1000, S).split(".");
    expect(verificarSessao(`${agora + 999999}.${assinatura}`, S, agora)).toBe(false);
  });
  it("recusa outro segredo", () => {
    expect(verificarSessao(assinarSessao(agora + 1000, S), "outro", agora)).toBe(false);
  });
  it("recusa lixo sem lançar", () => {
    const valido = assinarSessao(agora + 1000, S);
    for (const v of [undefined, "", "abc", "123.", ".abc", valido.slice(0, -3), valido + "x"]) {
      expect(verificarSessao(v, S, agora)).toBe(false);
    }
  });
});
