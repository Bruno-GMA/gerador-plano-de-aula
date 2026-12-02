import { describe, expect, it } from "vitest";
import { decidirAcesso, verificarBasic } from "@/lib/auth";

const basic = (u: string, s: string) => "Basic " + Buffer.from(`${u}:${s}`, "utf-8").toString("base64");
const PROD = { APP_USUARIO: "prof", APP_SENHA: "s3nh@", NODE_ENV: "production" };

describe("verificarBasic", () => {
  it("aceita a credencial certa", () => {
    expect(verificarBasic(basic("prof", "s3nh@"), "prof", "s3nh@")).toBe(true);
  });
  it("aceita senha com dois-pontos e acentos", () => {
    expect(verificarBasic(basic("prof", "a:b:ção"), "prof", "a:b:ção")).toBe(true);
  });
  it.each([
    ["senha errada", basic("prof", "x")],
    ["usuário errado", basic("outra", "s3nh@")],
    ["header ausente", null],
    ["esquema diferente", "Bearer abc"],
    ["base64 inválido", "Basic ###"],
    ["sem dois-pontos", "Basic " + Buffer.from("profs3nh@").toString("base64")],
  ])("recusa %s", (_n, header) => {
    expect(verificarBasic(header, "prof", "s3nh@")).toBe(false);
  });
});

describe("decidirAcesso", () => {
  it("ok com credencial certa em produção", () => {
    expect(decidirAcesso(basic("prof", "s3nh@"), PROD)).toBe("ok");
  });
  it("nao_autorizado sem credencial", () => {
    expect(decidirAcesso(null, PROD)).toBe("nao_autorizado");
  });
  it("sem_config sem APP_SENHA em produção", () => {
    expect(decidirAcesso(basic("prof", ""), { NODE_ENV: "production" })).toBe("sem_config");
    expect(decidirAcesso(null, { APP_SENHA: "  ", NODE_ENV: "production" })).toBe("sem_config");
  });
  it("dispensa a autenticação em desenvolvimento sem APP_SENHA", () => {
    expect(decidirAcesso(null, { NODE_ENV: "development" })).toBe("ok");
  });
  it("exige a senha em desenvolvimento quando ela existe", () => {
    expect(decidirAcesso(null, { ...PROD, NODE_ENV: "development" })).toBe("nao_autorizado");
  });
});
