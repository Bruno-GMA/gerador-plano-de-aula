import { createHash, timingSafeEqual } from "node:crypto";
import { SESSAO_COOKIE, SESSAO_DURACAO_MS, verificarSessao } from "@/lib/sessao";

export type Env = { APP_USUARIO?: string; APP_SENHA?: string; APP_SEGREDO_SESSAO?: string; NODE_ENV?: string };

export type ConfigAuth =
  | { modo: "aberto" }
  | { modo: "sem_config" }
  | { modo: "fechado"; usuario: string; senha: string; segredo: string };

export type Decisao =
  | { tipo: "seguir" }
  | { tipo: "redirecionar"; para: string }
  | { tipo: "erro"; status: 401 | 500; erro: string };

const MSG_SESSAO = "Sessão expirada. Entre de novo.";
const MSG_CONFIG = "Login não configurado no servidor.";
const PUBLICAS = new Set(["/entrar", "/api/entrar", "/api/sair"]);

export function configAuth(env: Env): ConfigAuth {
  const senha = env.APP_SENHA?.trim() ? env.APP_SENHA : undefined;
  if (!senha) return env.NODE_ENV === "development" ? { modo: "aberto" } : { modo: "sem_config" };
  const segredo = env.APP_SEGREDO_SESSAO ?? "";
  if (segredo.length < 32) return { modo: "sem_config" };
  return { modo: "fechado", usuario: env.APP_USUARIO ?? "", senha, segredo };
}

// Compara os hashes (mesmo tamanho), em tempo constante: o tamanho da senha também não vaza.
const igual = (a: string, b: string) =>
  timingSafeEqual(createHash("sha256").update(a).digest(), createHash("sha256").update(b).digest());

export function credenciaisCorretas(usuario: string, senha: string, esperadoU: string, esperadoS: string): boolean {
  const okU = igual(usuario, esperadoU);
  const okS = igual(senha, esperadoS);
  return okU && okS;
}

/**
 * Só caminho interno. O parser de URL ignora tab/CR/LF e trata `\` como `/`, então recusamos
 * controles e barra invertida, e confirmamos pelo parser que a origem não muda.
 * `/entrar` também vira `/` (evita laço).
 */
export function voltaSegura(v: string | null | undefined): string {
  if (typeof v !== "string" || !v.startsWith("/")) return "/";
  if (/[\x00-\x1f\x7f\\]/.test(v)) return "/";
  let u: URL;
  try {
    u = new URL(v, "http://x");
  } catch {
    return "/";
  }
  if (u.origin !== "http://x") return "/";
  if (u.pathname === "/entrar" || u.pathname.startsWith("/entrar/")) return "/";
  const saida = u.pathname + u.search + u.hash;
  // A normalização colapsa `/.//x` em `//x` (protocolo relativo): confere o resultado final.
  if (saida.startsWith("//") || saida.startsWith("/\\")) return "/";
  return saida;
}

/** Atrás do Traefik, a última entrada do X-Forwarded-For é a que o proxy acrescentou (as anteriores o cliente pode forjar). */
export function ipCliente(xff: string | null): string | null {
  if (!xff) return null;
  const ultimo = xff.split(",").pop()?.trim();
  return ultimo ? ultimo : null;
}

export function lerCookie(header: string | null, nome: string): string | undefined {
  if (!header) return undefined;
  for (const parte of header.split(";")) {
    const i = parte.indexOf("=");
    if (i < 0) continue;
    if (parte.slice(0, i).trim() === nome) return parte.slice(i + 1).trim();
  }
  return undefined;
}

export function decidirRota(
  caminho: string,
  busca: string,
  cookie: string | undefined,
  env: Env,
  agoraMs: number,
): Decisao {
  const cfg = configAuth(env);
  if (cfg.modo === "sem_config") return { tipo: "erro", status: 500, erro: MSG_CONFIG };
  const logado = cfg.modo === "aberto" || verificarSessao(cookie, cfg.segredo, agoraMs);
  if (caminho === "/entrar") return logado ? { tipo: "redirecionar", para: "/" } : { tipo: "seguir" };
  if (PUBLICAS.has(caminho) || logado) return { tipo: "seguir" };
  if (caminho.startsWith("/api/")) return { tipo: "erro", status: 401, erro: MSG_SESSAO };
  return { tipo: "redirecionar", para: `/entrar?volta=${encodeURIComponent(caminho + busca)}` };
}

/** Recusa de rota de API (sessão + exigência de JSON no POST), ou `null` se liberada. */
export function recusaApi(req: Request, env: Env = process.env, agoraMs = Date.now()): Response | null {
  const d = decidirRota("/api/protegida", "", lerCookie(req.headers.get("cookie"), SESSAO_COOKIE), env, agoraMs);
  if (d.tipo === "erro") return Response.json({ erro: d.erro }, { status: d.status });
  return exigirJson(req);
}

/** Defesa de CSRF: um formulário de outro site não consegue enviar `application/json`. */
export function exigirJson(req: Request): Response | null {
  if (req.method === "POST" && !(req.headers.get("content-type") ?? "").toLowerCase().startsWith("application/json"))
    return Response.json({ erro: "Envie JSON." }, { status: 415 });
  return null;
}

const atributos = (env: Env) => `HttpOnly; SameSite=Lax; Path=/${env.NODE_ENV === "development" ? "" : "; Secure"}`;

export function cookieSessao(valor: string, env: Env): string {
  return `${SESSAO_COOKIE}=${valor}; ${atributos(env)}; Max-Age=${SESSAO_DURACAO_MS / 1000}`;
}

export function cookieApagado(env: Env): string {
  return `${SESSAO_COOKIE}=; ${atributos(env)}; Max-Age=0`;
}
