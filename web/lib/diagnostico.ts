import fs from "node:fs/promises";
import path from "node:path";
import type { Config } from "./config";
import { registrar } from "./registro";

export type Diagnostico = {
  raiz: string;
  bncc_db: string;
  logs_db: string;
  llama_url: string;
  problemas: string[];
};

const existe = (p: string, modo: number) =>
  fs.access(p, modo).then(
    () => true,
    () => false,
  );

/** Explica uma falha do fetch: o Node esconde ECONNREFUSED & cia. em `cause`. */
function motivo(e: unknown): string {
  const causa = (e as { cause?: { code?: string; message?: string } }).cause;
  return causa?.code ?? causa?.message ?? (e as Error).message;
}

/**
 * Confere, sem abrir os SQLite (quem os abre é o Python), se os caminhos e o llama-server estão onde o ambiente diz.
 * Caminhos relativos valem a partir de APP_RAIZ, como no subprocesso.
 */
export async function verificarConfig(cfg: Config): Promise<Diagnostico> {
  const bncc = path.resolve(cfg.raizApp, cfg.bnccDb);
  const logs = path.resolve(cfg.raizApp, cfg.logsDb);
  const problemas: string[] = [];

  if (!(await existe(path.join(cfg.raizApp, "plano", "gerar.py"), fs.constants.R_OK)))
    problemas.push(`APP_RAIZ: ${cfg.raizApp} não tem plano/gerar.py`);
  if (!(await existe(bncc, fs.constants.R_OK)))
    problemas.push(`BNCC_DB=${cfg.bnccDb}: ${bncc} não existe ou não pode ser lido`);
  const logsOk = (await existe(logs, fs.constants.F_OK))
    ? await existe(logs, fs.constants.R_OK | fs.constants.W_OK)
    : await existe(path.dirname(logs), fs.constants.W_OK);
  if (!logsOk) problemas.push(`LOGS_DB=${cfg.logsDb}: ${logs} não pode ser gravado (ou o diretório não existe)`);

  const props = `${cfg.llamaUrl.replace(/\/+$/, "")}/props`;
  try {
    const r = await fetch(props, { signal: AbortSignal.timeout(3000) });
    if (!r.ok) problemas.push(`LLAMA_URL: ${props} respondeu ${r.status}`);
  } catch (e) {
    problemas.push(`LLAMA_URL: ${props} inacessível (${motivo(e)}); no contêiner, 127.0.0.1 é o próprio contêiner`);
  }
  return { raiz: cfg.raizApp, bncc_db: bncc, logs_db: logs, llama_url: cfg.llamaUrl, problemas };
}

/** Na partida do servidor: uma linha `config_verificada` no log, de nível erro se algo estiver fora do lugar. */
export async function verificarNaPartida(cfg: Config): Promise<void> {
  try {
    const d = await verificarConfig(cfg);
    registrar(d.problemas.length ? "erro" : "info", "config_verificada", d);
  } catch (e) {
    registrar("erro", "config_verificada", { problemas: [`verificação falhou: ${(e as Error).message}`] });
  }
}
