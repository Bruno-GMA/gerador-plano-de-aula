import { createHash, timingSafeEqual } from "node:crypto";

type Env = { APP_USUARIO?: string; APP_SENHA?: string; NODE_ENV?: string };
export type Acesso = "ok" | "nao_autorizado" | "sem_config";

// Compara os hashes (mesmo tamanho), em tempo constante: o tamanho da senha também não vaza.
const igual = (a: string, b: string) =>
  timingSafeEqual(createHash("sha256").update(a).digest(), createHash("sha256").update(b).digest());

export function verificarBasic(header: string | null, usuario: string, senha: string): boolean {
  const m = /^Basic\s+([A-Za-z0-9+/]+={0,2})$/.exec(header?.trim() ?? "");
  if (!m) return false;
  const decodificado = Buffer.from(m[1], "base64").toString("utf-8");
  const i = decodificado.indexOf(":");
  if (i < 0) return false;
  const okUsuario = igual(decodificado.slice(0, i), usuario);
  const okSenha = igual(decodificado.slice(i + 1), senha);
  return okUsuario && okSenha;
}

export function decidirAcesso(header: string | null, env: Env = process.env): Acesso {
  const senha = env.APP_SENHA?.trim() ? env.APP_SENHA : undefined;
  if (!senha) return env.NODE_ENV === "development" ? "ok" : "sem_config";
  return verificarBasic(header, env.APP_USUARIO ?? "", senha) ? "ok" : "nao_autorizado";
}

/** Resposta de recusa, ou `null` se o acesso foi liberado. Usado no proxy e de novo em cada rota de API. */
export function recusa(header: string | null, env: Env = process.env): Response | null {
  const acesso = decidirAcesso(header, env);
  if (acesso === "ok") return null;
  if (acesso === "sem_config") return new Response("APP_SENHA não configurada.", { status: 500 });
  return new Response("Autenticação necessária.", {
    status: 401,
    headers: { "WWW-Authenticate": 'Basic realm="gerador", charset="UTF-8"' },
  });
}
