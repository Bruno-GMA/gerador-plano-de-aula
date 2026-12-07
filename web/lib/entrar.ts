import { configAuth, cookieSessao, credenciaisCorretas, type Env } from "@/lib/auth";
import { assinarSessao, SESSAO_DURACAO_MS } from "@/lib/sessao";
import type { Limitador } from "@/lib/tentativas";

export type Resultado = { status: number; corpo: { ok: true } | { erro: string }; setCookie?: string };
type Deps = { agoraMs: number; limitador: Limitador; esperar: (ms: number) => Promise<void> };

export async function processarEntrada(corpo: unknown, ip: string | null, env: Env, deps: Deps): Promise<Resultado> {
  const cfg = configAuth(env);
  if (cfg.modo === "sem_config") return { status: 500, corpo: { erro: "Login não configurado no servidor." } };
  if (cfg.modo === "aberto") return { status: 200, corpo: { ok: true } };

  const { agoraMs, limitador, esperar } = deps;
  if (ip && limitador.bloqueado(ip, agoraMs))
    return { status: 429, corpo: { erro: "Muitas tentativas. Espere alguns minutos." } };

  const c = (corpo ?? {}) as { usuario?: unknown; senha?: unknown };
  const certo =
    typeof c.usuario === "string" &&
    typeof c.senha === "string" &&
    credenciaisCorretas(c.usuario, c.senha, cfg.usuario, cfg.senha);

  if (certo) {
    if (ip) limitador.zerar(ip);
    return {
      status: 200,
      corpo: { ok: true },
      setCookie: cookieSessao(assinarSessao(agoraMs + SESSAO_DURACAO_MS, cfg.segredo), env),
    };
  }
  if (ip) limitador.registrarErro(ip, agoraMs);
  else await esperar(1000); // sem IP não há contador: o atraso é o freio
  return { status: 401, corpo: { erro: "Usuário ou senha incorretos" } };
}
