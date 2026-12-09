import { execFile, spawn } from "node:child_process";
import type { Config } from "./config";
import { registrar, type Nivel } from "./registro";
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

const STDERR_MAX = 2000;

function nivelDo(status: string): Nivel {
  if (status === "ok" || status === "sem_candidatas") return "info";
  if (status === "entrada_invalida" || status === "saida_invalida") return "aviso";
  return "erro";
}

/** Inicia `plano.gerar --stream-json` e devolve o NDJSON dele; `null` se já houver uma geração em curso. */
export function iniciarGeracao(entrada: EntradaGeracao, cfg: Config): ReadableStream<Uint8Array> | null {
  if (emCurso) return null;
  emCurso = true;
  const codificador = new TextEncoder();
  let aberto = true;
  let viuFim = false;
  const inicio = Date.now();
  // o que vai para o log do servidor; nunca o texto da professora
  const resumo: Record<string, unknown> = { template: entrada.template };
  let stderr = "";

  return new ReadableStream<Uint8Array>({
    start(controller) {
      const enviar = (linha: string) => {
        if (aberto) controller.enqueue(codificador.encode(linha + "\n"));
      };
      let terminou = false;
      const terminar = (extra: Record<string, unknown> = {}) => {
        if (terminou) return;
        terminou = true;
        emCurso = false;
        Object.assign(resumo, extra, { duracao_ms: Date.now() - inicio });
        if (!viuFim) resumo.status ??= "sem_fim";
        const status = String(resumo.status);
        if (status !== "ok" && stderr) resumo.stderr = stderr;
        registrar(nivelDo(status), "geracao_fim", resumo);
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
        terminar({ status: "nao_iniciou", erro: (erro as Error).message });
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
            const evento = JSON.parse(linha) as { tipo?: string; status?: string; log_id?: number | null; erro?: string };
            if (evento.tipo === "fim") {
              viuFim = true;
              Object.assign(resumo, { status: evento.status, log_id: evento.log_id ?? null });
              if (evento.erro) resumo.erro = evento.erro;
            }
          } catch {
            continue; // linha que não é evento: não repassa
          }
          enviar(linha);
        }
      });
      proc.stderr!.setEncoding("utf-8");
      proc.stderr!.on("data", (d: string) => {
        stderr = (stderr + d).slice(-STDERR_MAX); // o fim do stderr (ex.: a última linha de um traceback)
      });
      proc.stdin!.on("error", () => {}); // processo que morre antes de ler o stdin
      proc.on("error", (erro) => terminar({ status: "nao_iniciou", erro: erro.message }));
      proc.on("close", (codigo, sinal) => terminar({ codigo_saida: codigo, ...(sinal ? { sinal } : {}) }));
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
      registrar("erro", "avaliacao_falhou", { log_id: a.log_id, erro: motivo.slice(-STDERR_MAX) });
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
