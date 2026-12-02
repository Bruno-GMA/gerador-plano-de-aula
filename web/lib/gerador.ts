import { execFile, spawn } from "node:child_process";
import type { Config } from "./config";
import type { Avaliacao, EntradaGeracao } from "./validar";

/** Uma geração por vez: são 2 núcleos e uma usuária. Solta quando o processo termina, não quando a aba fecha. */
let emCurso = false;

const FIM_SINTETICO = {
  tipo: "fim",
  status: "erro_servidor",
  log_id: null,
  plano: null,
  erro: "O gerador parou inesperadamente.",
};

// PYTHONUTF8: o contêiner pode não ter locale UTF-8, e o texto/JSON têm acentos.
const ambiente = () => ({ ...process.env, PYTHONUTF8: "1" });

// Valores sempre no formato --flag=valor: um valor que comece com "-" não vira outra flag.
const flag = (nome: string, valor: string | undefined) => (valor === undefined ? [] : [`--${nome}=${valor}`]);

function argumentosGerar(e: EntradaGeracao, cfg: Config): string[] {
  return [
    ...cfg.python.slice(1),
    "-m",
    "plano.gerar",
    "--stream-json",
    "--texto-stdin",
    ...flag("template", e.template),
    ...flag("turma", e.turma),
    ...flag("etapa", e.etapa),
    ...flag("periodo", e.periodo),
    ...flag("url", cfg.llamaUrl),
    ...flag("bncc-db", cfg.bnccDb),
    ...flag("logs-db", cfg.logsDb),
    ...flag("proc-root", cfg.procRoot),
    ...flag("build-info", cfg.buildInfo),
    ...flag("bench-lock", cfg.benchLock),
    ...flag("host", cfg.host),
  ];
}

/** Inicia `plano.gerar --stream-json` e devolve o NDJSON dele; `null` se já houver uma geração em curso. */
export function iniciarGeracao(entrada: EntradaGeracao, cfg: Config): ReadableStream<Uint8Array> | null {
  if (emCurso) return null;
  emCurso = true;
  const codificador = new TextEncoder();
  let aberto = true;
  let viuFim = false;

  return new ReadableStream<Uint8Array>({
    start(controller) {
      const enviar = (linha: string) => {
        if (aberto) controller.enqueue(codificador.encode(linha + "\n"));
      };
      let terminou = false;
      const terminar = () => {
        if (terminou) return;
        terminou = true;
        emCurso = false;
        if (!viuFim) enviar(JSON.stringify(FIM_SINTETICO));
        if (aberto) {
          aberto = false;
          controller.close();
        }
      };

      let proc: ReturnType<typeof spawn>;
      try {
        proc = spawn(cfg.python[0], argumentosGerar(entrada, cfg), {
          cwd: cfg.raizApp,
          env: ambiente(),
          stdio: ["pipe", "pipe", "pipe"],
        });
      } catch (erro) {
        // argumento inválido (ex.: \0) ou grande demais: o spawn lança na hora; a trava não pode ficar presa
        console.error(`plano.gerar não iniciou: ${(erro as Error).message}`);
        terminar();
        return;
      }
      let resto = "";
      proc.stdout!.setEncoding("utf-8");
      proc.stdout!.on("data", (pedaco: string) => {
        const linhas = (resto + pedaco).split("\n");
        resto = linhas.pop() ?? "";
        for (const linha of linhas) {
          if (!linha.trim()) continue;
          try {
            if ((JSON.parse(linha) as { tipo?: string }).tipo === "fim") viuFim = true;
          } catch {
            continue; // linha que não é evento: não repassa
          }
          enviar(linha);
        }
      });
      let stderr = "";
      proc.stderr!.setEncoding("utf-8");
      proc.stderr!.on("data", (d: string) => {
        if (stderr.length < 500) stderr += d;
      });
      proc.stdin!.on("error", () => {}); // processo que morre antes de ler o stdin
      proc.on("error", (erro) => {
        console.error(`plano.gerar não iniciou: ${erro.message}`);
        terminar();
      });
      proc.on("close", (codigo) => {
        if (!viuFim) console.error(`plano.gerar saiu com código ${codigo} sem fim: ${stderr.slice(0, 500)}`);
        terminar();
      });
      proc.stdin!.end(entrada.texto, "utf-8");
    },
    cancel() {
      aberto = false; // a aba fechou: o processo segue até o fim e grava o log
    },
  });
}

export function registrarAvaliacao(a: Avaliacao, cfg: Config): Promise<{ ok: boolean; erro?: string }> {
  const args = [
    ...cfg.python.slice(1),
    "-m",
    "plano.logs",
    "avaliar",
    ...flag("db", cfg.logsDb),
    ...flag("id", String(a.log_id)),
    ...flag("usavel", a.usable ? "sim" : "nao"),
    ...flag("dificuldade", String(a.difficulty)),
    "--comentario-stdin", // texto da professora: pelo stdin, nunca na linha de comando
  ];
  return new Promise((resolve) => {
    const falhou = (motivo: string) => {
      console.error(`plano.logs avaliar falhou: ${motivo.slice(0, 500)}`);
      resolve({ ok: false, erro: "Não foi possível registrar a avaliação." });
    };
    try {
      const proc = execFile(cfg.python[0], args, { cwd: cfg.raizApp, env: ambiente(), timeout: 30_000 }, (erro, _out, stderr) =>
        erro ? falhou(String(stderr) || erro.message) : resolve({ ok: true }),
      );
      proc.stdin?.on("error", () => {});
      proc.stdin?.end(a.comment ?? "", "utf-8");
    } catch (erro) {
      falhou((erro as Error).message);
    }
  });
}
