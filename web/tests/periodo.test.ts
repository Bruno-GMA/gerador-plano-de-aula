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

describe("ano fora do intervalo (ano de 2 dígitos digitado)", () => {
  it("sextaDaSemana usa o calendário do próprio ano", () => expect(sextaDaSemana("0026-12-01")).toBe("0026-12-04"));
  it("ano fora de 2000–2099 é erro e não gera texto", () => {
    const p = mudarInicio(PERIODO_VAZIO, "0026-12-01");
    expect(checarPeriodo(p)).toEqual({ erro: "Confira o ano das datas" });
    expect(periodoTexto(p)).toBe("");
  });
});
