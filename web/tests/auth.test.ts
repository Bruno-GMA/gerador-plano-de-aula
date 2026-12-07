import { describe, expect, it } from "vitest";
import {
  configAuth,
  cookieApagado,
  cookieSessao,
  credenciaisCorretas,
  decidirRota,
  ipCliente,
  lerCookie,
  recusaApi,
  voltaSegura,
} from "@/lib/auth";
import { assinarSessao } from "@/lib/sessao";

const SEGREDO = "x".repeat(40);
const PROD = { APP_USUARIO: "prof", APP_SENHA: "s3nh@", APP_SEGREDO_SESSAO: SEGREDO, NODE_ENV: "production" };
const AGORA = 1_700_000_000_000;
const valido = assinarSessao(AGORA + 60_000, SEGREDO);

describe("configAuth", () => {
  it("aberto em development sem senha", () => {
    expect(configAuth({ NODE_ENV: "development" })).toEqual({ modo: "aberto" });
  });
  it("sem_config em produção sem senha", () => {
    expect(configAuth({ NODE_ENV: "production" })).toEqual({ modo: "sem_config" });
    expect(configAuth({ APP_SENHA: "  ", NODE_ENV: "production" })).toEqual({ modo: "sem_config" });
  });
  it("sem_config com senha e segredo curto (inclusive em development)", () => {
    expect(configAuth({ ...PROD, APP_SEGREDO_SESSAO: "curto" })).toEqual({ modo: "sem_config" });
    expect(configAuth({ ...PROD, APP_SEGREDO_SESSAO: undefined, NODE_ENV: "development" })).toEqual({ modo: "sem_config" });
  });
  it("fechado com tudo configurado", () => {
    expect(configAuth(PROD)).toEqual({ modo: "fechado", usuario: "prof", senha: "s3nh@", segredo: SEGREDO });
  });
});

describe("credenciaisCorretas", () => {
  it("aceita a certa, inclusive com dois-pontos e acentos", () => {
    expect(credenciaisCorretas("prof", "s3nh@", "prof", "s3nh@")).toBe(true);
    expect(credenciaisCorretas("prof", "a:b:ção", "prof", "a:b:ção")).toBe(true);
  });
  it("recusa usuário ou senha errados", () => {
    expect(credenciaisCorretas("prof", "x", "prof", "s3nh@")).toBe(false);
    expect(credenciaisCorretas("outra", "s3nh@", "prof", "s3nh@")).toBe(false);
  });
});

describe("voltaSegura", () => {
  it.each([
    ["/", "/"],
    ["/?x=1", "/?x=1"],
    ["/plano/1", "/plano/1"],
    ["/\t/evil.com", "/"],
    ["/\n/evil.com", "/"],
    ["/\r\\evil.com", "/"],
    ["javascript:alert(1)", "/"],
    ["/entrar", "/"],
    ["/entrar?volta=%2F", "/"],
    ["/.//evil.com", "/"],
    ["/a/..//evil.com", "/"],
    ["/a/../b", "/b"],
    ["//evil.com", "/"],
    ["/\\evil.com", "/"],
    ["https://evil.com", "/"],
    ["evil", "/"],
    ["", "/"],
    [null, "/"],
    [undefined, "/"],
  ])("%j -> %j", (v, esperado) => {
    expect(voltaSegura(v)).toBe(esperado);
  });
});

describe("ipCliente", () => {
  it("usa a última entrada", () => {
    expect(ipCliente("1.1.1.1, 2.2.2.2 , 3.3.3.3")).toBe("3.3.3.3");
    expect(ipCliente("9.9.9.9")).toBe("9.9.9.9");
    expect(ipCliente("1.1.1.1, 2.2.2.2 ")).toBe("2.2.2.2");
  });
  it("null sem cabeçalho ou vazio", () => {
    expect(ipCliente(null)).toBeNull();
    expect(ipCliente("")).toBeNull();
    expect(ipCliente(" , ")).toBeNull();
  });
});

describe("lerCookie", () => {
  it("lê pelo nome", () => {
    expect(lerCookie("a=1; sessao=x.y", "sessao")).toBe("x.y");
    expect(lerCookie("a=1", "sessao")).toBeUndefined();
    expect(lerCookie(null, "sessao")).toBeUndefined();
  });
});

describe("decidirRota", () => {
  it("página sem cookie vai para /entrar com volta", () => {
    expect(decidirRota("/", "", undefined, PROD, AGORA)).toEqual({ tipo: "redirecionar", para: "/entrar?volta=%2F" });
    expect(decidirRota("/x", "?a=1", undefined, PROD, AGORA)).toEqual({
      tipo: "redirecionar",
      para: "/entrar?volta=" + encodeURIComponent("/x?a=1"),
    });
  });
  it("cookie expirado em / redireciona", () => {
    const expirado = assinarSessao(AGORA - 1, SEGREDO);
    expect(decidirRota("/", "", expirado, PROD, AGORA)).toEqual({ tipo: "redirecionar", para: "/entrar?volta=%2F" });
  });
  it("API sem cookie dá 401", () => {
    expect(decidirRota("/api/gerar", "", undefined, PROD, AGORA)).toEqual({
      tipo: "erro",
      status: 401,
      erro: "Sessão expirada. Entre de novo.",
    });
  });
  it("com cookie válido segue; em /entrar volta para /", () => {
    expect(decidirRota("/", "", valido, PROD, AGORA)).toEqual({ tipo: "seguir" });
    expect(decidirRota("/entrar", "", valido, PROD, AGORA)).toEqual({ tipo: "redirecionar", para: "/" });
  });
  it("rotas públicas seguem sem cookie", () => {
    for (const p of ["/entrar", "/api/entrar", "/api/sair"])
      expect(decidirRota(p, "", undefined, PROD, AGORA)).toEqual({ tipo: "seguir" });
  });
  it("sem_config dá 500 em tudo", () => {
    const env = { NODE_ENV: "production" };
    for (const p of ["/", "/entrar", "/api/entrar"])
      expect(decidirRota(p, "", valido, env, AGORA)).toEqual({
        tipo: "erro",
        status: 500,
        erro: "Login não configurado no servidor.",
      });
  });
  it("aberto: segue em / e redireciona /entrar para /", () => {
    const env = { NODE_ENV: "development" };
    expect(decidirRota("/", "", undefined, env, AGORA)).toEqual({ tipo: "seguir" });
    expect(decidirRota("/entrar", "", undefined, env, AGORA)).toEqual({ tipo: "redirecionar", para: "/" });
  });
});

describe("recusaApi", () => {
  const req = (metodo: string, cookie?: string, tipo?: string) =>
    new Request("http://x/api/gerar", {
      method: metodo,
      headers: { ...(cookie ? { cookie: `sessao=${cookie}` } : {}), ...(tipo ? { "content-type": tipo } : {}) },
    });
  it("401 sem sessão", async () => {
    const r = recusaApi(req("POST", undefined, "application/json"), PROD, AGORA)!;
    expect(r.status).toBe(401);
    expect(await r.json()).toEqual({ erro: "Sessão expirada. Entre de novo." });
  });
  it("500 sem config", async () => {
    const r = recusaApi(req("GET"), { NODE_ENV: "production" }, AGORA)!;
    expect(r.status).toBe(500);
    expect(await r.json()).toEqual({ erro: "Login não configurado no servidor." });
  });
  it("415 em POST sem JSON", async () => {
    const r = recusaApi(req("POST", valido, "application/x-www-form-urlencoded"), PROD, AGORA)!;
    expect(r.status).toBe(415);
    expect(await r.json()).toEqual({ erro: "Envie JSON." });
  });
  it("libera POST JSON e GET com sessão; em aberto libera", () => {
    expect(recusaApi(req("POST", valido, "application/json; charset=utf-8"), PROD, AGORA)).toBeNull();
    expect(recusaApi(req("GET", valido), PROD, AGORA)).toBeNull();
    expect(recusaApi(req("GET"), { NODE_ENV: "development" }, AGORA)).toBeNull();
  });
});

describe("cookies", () => {
  it("cookieSessao tem os atributos", () => {
    const c = cookieSessao("v", PROD);
    for (const t of ["sessao=v", "HttpOnly", "SameSite=Lax", "Path=/", "Max-Age=2592000", "Secure"]) expect(c).toContain(t);
    expect(cookieSessao("v", { ...PROD, NODE_ENV: "development" })).not.toContain("Secure");
  });
  it("cookieApagado zera", () => {
    const c = cookieApagado(PROD);
    expect(c).toContain("sessao=;");
    expect(c).toContain("Max-Age=0");
    expect(c).toContain("HttpOnly");
  });
});
