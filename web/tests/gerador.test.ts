import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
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
afterEach(() => {
  vi.restoreAllMocks();
  fs.rmSync(dir, { recursive: true, force: true });
});

/** Linhas JSON que o gerador escreveu no log do servidor (console.log/warn/error). */
function capturarLog(): Record<string, unknown>[] {
  const linhas: Record<string, unknown>[] = [];
  const guardar = (l: unknown) => {
    linhas.push(JSON.parse(String(l)));
  };
  vi.spyOn(console, "log").mockImplementation(guardar);
  vi.spyOn(console, "warn").mockImplementation(guardar);
  vi.spyOn(console, "error").mockImplementation(guardar);
  return linhas;
}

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
    const depois = iniciarGeracao(entrada("ok"), cfg);
    expect(depois).not.toBeNull();
    await ler(depois!); // sem esperar, o processo terminaria durante o teste seguinte
  });
});

describe("log do servidor", () => {
  it("registra o fim de uma geração ok, sem o texto da professora", async () => {
    const log = capturarLog();
    await ler(iniciarGeracao(entrada("ok"), cfg)!);
    expect(log).toHaveLength(1);
    expect(log[0]).toMatchObject({ nivel: "info", evento: "geracao_fim", template: "ok", status: "ok", log_id: 7, codigo_saida: 0 });
    expect(typeof log[0].duracao_ms).toBe("number");
    expect(typeof log[0].ts).toBe("string");
    expect(log[0]).not.toHaveProperty("stderr");
    expect(JSON.stringify(log)).not.toContain("notícia");
  });

  it("registra erro, mensagem e stderr quando o fim é de erro", async () => {
    const log = capturarLog();
    await ler(iniciarGeracao(entrada("falha"), cfg)!);
    expect(log).toHaveLength(1);
    expect(log[0]).toMatchObject({ nivel: "erro", evento: "geracao_fim", status: "erro_servidor", log_id: null, codigo_saida: 3 });
    expect(log[0].erro).toBe("banco da BNCC inacessível");
    expect(log[0].stderr).toContain("/app/data/bncc.sqlite");
  });

  it("registra o processo que morre sem fim, com o stderr", async () => {
    const log = capturarLog();
    await ler(iniciarGeracao(entrada("morre"), cfg)!);
    expect(log).toHaveLength(1);
    expect(log[0]).toMatchObject({ nivel: "erro", evento: "geracao_fim", status: "sem_fim", codigo_saida: 3 });
    expect(log[0].stderr).toContain("falha simulada");
  });

  it("registra o executável que não existe uma vez só", async () => {
    const log = capturarLog();
    await ler(iniciarGeracao(entrada("ok"), { ...cfg, python: ["/nao/existe/python3"] })!);
    expect(log).toHaveLength(1);
    expect(log[0]).toMatchObject({ nivel: "erro", evento: "geracao_fim", status: "nao_iniciou" });
    expect(String(log[0].erro)).toContain("ENOENT");
  });

  it("registra a avaliação que falhou", async () => {
    const log = capturarLog();
    await registrarAvaliacao({ log_id: 999, usable: false, difficulty: 5, comment: "segredo" }, cfg);
    expect(log[0]).toMatchObject({ nivel: "erro", evento: "avaliacao_falhou", log_id: 999 });
    expect(JSON.stringify(log)).not.toContain("segredo");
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
