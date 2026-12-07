import { createHmac, timingSafeEqual } from "node:crypto";

export const SESSAO_COOKIE = "sessao";
export const SESSAO_DURACAO_MS = 30 * 24 * 3600 * 1000;

const hmac = (expira: string, segredo: string) =>
  createHmac("sha256", segredo).update(expira).digest("base64url");

/** Valor do cookie: `<expiraMs>.<hmac base64url>`. Sem estado no servidor. */
export function assinarSessao(expiraMs: number, segredo: string): string {
  const expira = String(expiraMs);
  return `${expira}.${hmac(expira, segredo)}`;
}

export function verificarSessao(valor: string | undefined, segredo: string, agoraMs: number): boolean {
  if (!valor) return false;
  const i = valor.lastIndexOf(".");
  if (i < 0) return false;
  const expira = valor.slice(0, i);
  const assinatura = valor.slice(i + 1);
  if (!/^[0-9]+$/.test(expira)) return false;
  const expiraMs = Number(expira);
  if (!Number.isSafeInteger(expiraMs) || expiraMs <= 0 || expiraMs <= agoraMs) return false;
  const esperado = Buffer.from(hmac(expira, segredo));
  const recebido = Buffer.from(assinatura);
  // timingSafeEqual lança se os tamanhos diferem: confere antes.
  if (esperado.length !== recebido.length) return false;
  return timingSafeEqual(esperado, recebido);
}
