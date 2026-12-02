import path from "node:path";

/** Onde o pipeline Python está e com que caminhos ele roda. Tudo vem do ambiente (ver .env.example). */
export type Config = {
  /** Executável e argumentos iniciais (ex.: ["python3"]); o resto é `-m plano...`. */
  python: string[];
  /** Diretório de trabalho do Python (onde ficam `plano/` e `schemas/`). */
  raizApp: string;
  llamaUrl: string;
  bnccDb: string;
  logsDb: string;
  procRoot?: string;
  buildInfo?: string;
  benchLock?: string;
  host?: string;
};

const opcional = (v: string | undefined) => (v && v.trim() ? v.trim() : undefined);

export function config(env: NodeJS.ProcessEnv = process.env): Config {
  return {
    python: (opcional(env.PYTHON) ?? "python3").split(/\s+/),
    raizApp: path.resolve(/* turbopackIgnore: true */ opcional(env.APP_RAIZ) ?? ".."),
    llamaUrl: opcional(env.LLAMA_URL) ?? "http://127.0.0.1:8080",
    bnccDb: opcional(env.BNCC_DB) ?? "data/bncc.sqlite",
    logsDb: opcional(env.LOGS_DB) ?? "data/logs.sqlite",
    procRoot: opcional(env.PROC_ROOT),
    buildInfo: opcional(env.BUILD_INFO),
    benchLock: opcional(env.BENCH_LOCK),
    host: opcional(env.GERADOR_HOST),
  };
}

export function schemasDir(cfg: Config): string {
  return path.join(cfg.raizApp, "schemas");
}
