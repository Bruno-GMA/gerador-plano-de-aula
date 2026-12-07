import { describe, expect, it, vi } from "vitest";
import { processarEntrada } from "@/lib/entrar";
import { criarLimitador } from "@/lib/tentativas";

const SEGREDO = "x".repeat(40);
const PROD = { APP_USUARIO: "prof", APP_SENHA: "s3nh@", APP_SEGREDO_SESSAO: SEGREDO, NODE_ENV: "production" };
const CERTA = { usuario: "prof", senha: "s3nh@" };
const ERRADA = { usuario: "prof", senha: "x" };
const T0 = 1_700_000_000_000;

const novo = () => {
  const esperar = vi.fn(async () => {});
  return { esperar, deps: { agoraMs: T0, limitador: criarLimitador(), esperar } };
};

describe("processarEntrada", () => {
  it("acerto dá 200 e cookie", async () => {
    const { deps } = novo();
    const r = await processarEntrada(CERTA, "1.1.1.1", PROD, deps);
    expect(r.status).toBe(200);
    expect(r.corpo).toEqual({ ok: true });
    for (const t of ["HttpOnly", "SameSite=Lax", "Max-Age=2592000", "Secure"]) expect(r.setCookie).toContain(t);
    expect(r.setCookie!.startsWith("sessao=")).toBe(true);
  });
  it("erro dá 401", async () => {
    const { deps } = novo();
    const r = await processarEntrada(ERRADA, "1.1.1.1", PROD, deps);
    expect(r.status).toBe(401);
    expect(r.corpo).toEqual({ erro: "Usuário ou senha incorretos" });
    expect(r.setCookie).toBeUndefined();
  });
  it("5 erros e a 6ª dá 429 mesmo com senha certa; libera após 15 min", async () => {
    const { deps } = novo();
    for (let i = 0; i < 5; i++) expect((await processarEntrada(ERRADA, "1.1.1.1", PROD, deps)).status).toBe(401);
    const r = await processarEntrada(CERTA, "1.1.1.1", PROD, deps);
    expect(r.status).toBe(429);
    expect(r.corpo).toEqual({ erro: "Muitas tentativas. Espere alguns minutos." });
    expect((await processarEntrada(CERTA, "2.2.2.2", PROD, deps)).status).toBe(200);
    const depois = await processarEntrada(CERTA, "1.1.1.1", PROD, { ...deps, agoraMs: T0 + 15 * 60_000 + 1 });
    expect(depois.status).toBe(200);
  });
  it("acerto zera o contador", async () => {
    const { deps } = novo();
    for (let i = 0; i < 4; i++) await processarEntrada(ERRADA, "1.1.1.1", PROD, deps);
    await processarEntrada(CERTA, "1.1.1.1", PROD, deps);
    for (let i = 0; i < 5; i++) expect((await processarEntrada(ERRADA, "1.1.1.1", PROD, deps)).status).toBe(401);
  });
  it("sem IP: nunca 429 e espera 1 s por erro", async () => {
    const { deps, esperar } = novo();
    for (let i = 0; i < 10; i++) expect((await processarEntrada(ERRADA, null, PROD, deps)).status).toBe(401);
    expect(esperar).toHaveBeenCalledTimes(10);
    expect(esperar).toHaveBeenCalledWith(1000);
  });
  it("corpo inválido dá 401 e conta como erro", async () => {
    const { deps } = novo();
    expect((await processarEntrada(null, "1.1.1.1", PROD, deps)).status).toBe(401);
    expect((await processarEntrada({ usuario: 1 }, "1.1.1.1", PROD, deps)).status).toBe(401);
    for (let i = 0; i < 3; i++) await processarEntrada(null, "1.1.1.1", PROD, deps);
    expect((await processarEntrada(CERTA, "1.1.1.1", PROD, deps)).status).toBe(429);
  });
  it("sem_config dá 500", async () => {
    const { deps } = novo();
    const r = await processarEntrada(CERTA, "1.1.1.1", { NODE_ENV: "production" }, deps);
    expect(r.status).toBe(500);
  });
  it("aberto dá 200 sem cookie", async () => {
    const { deps } = novo();
    const r = await processarEntrada(CERTA, "1.1.1.1", { NODE_ENV: "development" }, deps);
    expect(r).toEqual({ status: 200, corpo: { ok: true } });
  });
});
