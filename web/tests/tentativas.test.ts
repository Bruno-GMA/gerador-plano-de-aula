import { describe, expect, it } from "vitest";
import { criarLimitador } from "@/lib/tentativas";

const JANELA = 15 * 60_000;

describe("limitador de tentativas", () => {
  it("bloqueia após 5 erros", () => {
    const l = criarLimitador();
    for (let i = 0; i < 5; i++) l.registrarErro("1.1.1.1", 1000 + i);
    expect(l.bloqueado("1.1.1.1", 2000)).toBe(true);
  });
  it("4 erros não bloqueiam", () => {
    const l = criarLimitador();
    for (let i = 0; i < 4; i++) l.registrarErro("1.1.1.1", 1000 + i);
    expect(l.bloqueado("1.1.1.1", 2000)).toBe(false);
  });
  it("libera após a janela", () => {
    const l = criarLimitador();
    for (let i = 0; i < 5; i++) l.registrarErro("1.1.1.1", 1000 + i);
    expect(l.bloqueado("1.1.1.1", 1000 + JANELA + 1)).toBe(false);
  });
  it("zerar libera", () => {
    const l = criarLimitador();
    for (let i = 0; i < 5; i++) l.registrarErro("1.1.1.1", 1000);
    l.zerar("1.1.1.1");
    expect(l.bloqueado("1.1.1.1", 1001)).toBe(false);
  });
  it("IPs independentes", () => {
    const l = criarLimitador();
    for (let i = 0; i < 5; i++) l.registrarErro("1.1.1.1", 1000);
    expect(l.bloqueado("2.2.2.2", 1001)).toBe(false);
  });
});
