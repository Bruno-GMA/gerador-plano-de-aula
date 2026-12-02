import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import type { Config } from "@/lib/config";
import { iniciarGeracao, registrarAvaliacao } from "@/lib/gerador";

const FAKE = path.resolve(__dirname, "fake-python.mjs");
const TEXTO = 'Leitura de "notícia"\ncom aspas';

let dir: string;
let cfg: Config;

beforeEach(() => {
  dir = fs.mkdtempSync(path.join(os.tmpdir(), "gerador-web-"));
  process.env.FAKE_STDIN_OUT = path.join(dir, "stdin.txt");
  process.env.FAKE_ARGV_OUT = path.join(dir, "argv.json");
  cfg = {
    python: ["node", FAKE],
    raizApp: dir,
    llamaUrl: "http://127.0.0.1:8080",
    bnccDb: "data/bncc.sqlite",
    logsDb: "data/logs.sqlite",
    host: "vps-x",
  };
});
afterEach(() => fs.rmSync(dir, { recursive: true, force: true }));

async function ler(stream: ReadableStream<Uint8Array>): Promise<Record<string, unknown>[]> {
  const texto = await new Response(stream).text();
  return texto
    .split("\n")
    .filter(Boolean)
    .map((l) => JSON.parse(l));
}

const entrada = (template: string) => ({ template, turma: "6º ano", etapa: "2º bimestre", texto: TEXTO });

describe("iniciarGeracao", () => {
  it("repassa os eventos e entrega o texto pelo stdin, nunca nos argumentos", async () => {
    const eventos = await ler(iniciarGeracao(entrada("ok"), cfg)!);
    expect(eventos.map((e) => e.tipo)).toEqual(["candidatas", "trecho", "trecho", "fim"]);
    expect(eventos.at(-1)).toMatchObject({ status: "ok", log_id: 7 });
    expect(fs.readFileSync(process.env.FAKE_STDIN_OUT!, "utf-8")).toBe(TEXTO);
    const argv = JSON.parse(fs.readFileSync(process.env.FAKE_ARGV_OUT!, "utf-8")) as string[];
    expect(argv.join(" ")).not.toContain("notícia");
    expect(argv).toContain("--stream-json");
    expect(argv).toContain("--texto-stdin");
    expect(argv).toContain("--host=vps-x");
  });

  it("sintetiza o fim quando o processo morre sem fim e solta a trava", async () => {
    const eventos = await ler(iniciarGeracao(entrada("morre"), cfg)!);
    expect(eventos.at(-1)).toEqual({
      tipo: "fim",
      status: "erro_servidor",
      log_id: null,
      plano: null,
      erro: "O gerador parou inesperadamente.",
    });
    const depois = iniciarGeracao(entrada("ok"), cfg);
    expect(depois).not.toBeNull();
    await ler(depois!);
  });

  it("recusa uma segunda geração enquanto a primeira roda", async () => {
    const primeira = iniciarGeracao(entrada("lento"), cfg)!;
    expect(iniciarGeracao(entrada("ok"), cfg)).toBeNull();
    await ler(primeira);
    const terceira = iniciarGeracao(entrada("ok"), cfg);
    expect(terceira).not.toBeNull();
    await ler(terceira!);
  });

  it("solta a trava quando o spawn lança exceção síncrona", async () => {
    const eventos = await ler(iniciarGeracao({ ...entrada("ok"), periodo: "x\u0000" }, cfg)!);
    expect(eventos.at(-1)).toMatchObject({ tipo: "fim", status: "erro_servidor", log_id: null });
    const depois = iniciarGeracao(entrada("ok"), cfg);
    expect(depois).not.toBeNull();
    await ler(depois!);
  });

  it("sintetiza o fim quando o executável não existe", async () => {
    const eventos = await ler(iniciarGeracao(entrada("ok"), { ...cfg, python: ["/nao/existe/python3"] })!);
    expect(eventos.at(-1)).toMatchObject({ tipo: "fim", status: "erro_servidor", log_id: null });
    expect(iniciarGeracao(entrada("ok"), cfg)).not.toBeNull();
  });
});

describe("registrarAvaliacao", () => {
  it("chama plano.logs avaliar com os valores", async () => {
    const r = await registrarAvaliacao({ log_id: 7, usable: true, difficulty: 2, comment: "-ok" }, cfg);
    expect(r).toEqual({ ok: true });
    const argv = JSON.parse(fs.readFileSync(process.env.FAKE_ARGV_OUT!, "utf-8")) as string[];
    expect(argv.slice(0, 3)).toEqual(["-m", "plano.logs", "avaliar"]);
    expect(argv).toEqual(expect.arrayContaining(["--id=7", "--usavel=sim", "--dificuldade=2", "--comentario-stdin"]));
    expect(argv.join(" ")).not.toContain("-ok");
    expect(fs.readFileSync(process.env.FAKE_STDIN_OUT!, "utf-8")).toBe("-ok");
  });

  it("devolve erro quando o processo falha", async () => {
    const r = await registrarAvaliacao({ log_id: 999, usable: false, difficulty: 5 }, cfg);
    expect(r.ok).toBe(false);
  });
});
