import fs from "node:fs";
import http from "node:http";
import type { AddressInfo } from "node:net";
import os from "node:os";
import path from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import type { Config } from "@/lib/config";
import { verificarConfig } from "@/lib/diagnostico";

let dir: string;
let servidor: http.Server | undefined;

beforeEach(() => {
  dir = fs.mkdtempSync(path.join(os.tmpdir(), "gerador-diag-"));
  fs.mkdirSync(path.join(dir, "plano"));
  fs.writeFileSync(path.join(dir, "plano", "gerar.py"), "");
  fs.mkdirSync(path.join(dir, "data"));
  fs.writeFileSync(path.join(dir, "data", "bncc.sqlite"), "");
});
afterEach(async () => {
  fs.rmSync(dir, { recursive: true, force: true });
  if (servidor) await new Promise((r) => servidor!.close(r));
  servidor = undefined;
});

async function llamaFalso(status = 200): Promise<string> {
  servidor = http.createServer((_req, res) => {
    res.statusCode = status;
    res.end("{}");
  });
  await new Promise<void>((r) => servidor!.listen(0, "127.0.0.1", r));
  return `http://127.0.0.1:${(servidor.address() as AddressInfo).port}`;
}

/** Uma porta que acabou de ser liberada: conexão recusada (a porta 1 o fetch recusa antes, como "bad port"). */
async function portaFechada(): Promise<string> {
  const s = http.createServer();
  await new Promise<void>((r) => s.listen(0, "127.0.0.1", r));
  const porta = (s.address() as AddressInfo).port;
  await new Promise((r) => s.close(r));
  return `http://127.0.0.1:${porta}`;
}

const cfgCom = (extra: Partial<Config>): Config => ({
  python: ["python3"],
  raizApp: dir,
  llamaUrl: "http://127.0.0.1:9",
  bnccDb: "data/bncc.sqlite",
  logsDb: "data/logs.sqlite",
  ...extra,
});

describe("verificarConfig", () => {
  it("sem problemas quando bancos e llama-server estão acessíveis", async () => {
    const r = await verificarConfig(cfgCom({ llamaUrl: await llamaFalso() }));
    expect(r.problemas).toEqual([]);
    expect(r.bncc_db).toBe(path.join(dir, "data", "bncc.sqlite"));
    expect(r.logs_db).toBe(path.join(dir, "data", "logs.sqlite"));
  });

  it("aponta o caminho absoluto do banco da BNCC que não existe", async () => {
    const r = await verificarConfig(cfgCom({ llamaUrl: await llamaFalso(), bnccDb: "outro/bncc.sqlite" }));
    expect(r.problemas).toHaveLength(1);
    expect(r.problemas[0]).toContain("BNCC_DB");
    expect(r.problemas[0]).toContain(path.join(dir, "outro", "bncc.sqlite"));
  });

  it("aponta o diretório dos logs que não existe", async () => {
    const r = await verificarConfig(cfgCom({ llamaUrl: await llamaFalso(), logsDb: "nada/logs.sqlite" }));
    expect(r.problemas).toHaveLength(1);
    expect(r.problemas[0]).toContain("LOGS_DB");
  });

  it("aponta APP_RAIZ sem o pipeline", async () => {
    fs.rmSync(path.join(dir, "plano"), { recursive: true });
    const r = await verificarConfig(cfgCom({ llamaUrl: await llamaFalso() }));
    expect(r.problemas.some((p) => p.includes("APP_RAIZ"))).toBe(true);
  });

  it("aponta o llama-server inacessível", async () => {
    const r = await verificarConfig(cfgCom({ llamaUrl: await portaFechada() }));
    expect(r.problemas).toHaveLength(1);
    expect(r.problemas[0]).toContain("LLAMA_URL");
    expect(r.problemas[0]).toContain("ECONNREFUSED");
  });

  it("aponta o llama-server que responde com erro", async () => {
    const r = await verificarConfig(cfgCom({ llamaUrl: await llamaFalso(503) }));
    expect(r.problemas[0]).toContain("503");
  });
});
