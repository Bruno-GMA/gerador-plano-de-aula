import { exigirJson, ipCliente } from "@/lib/auth";
import { processarEntrada } from "@/lib/entrar";
import { criarLimitador } from "@/lib/tentativas";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

// Contador em memória, no escopo do módulo: um processo só, zera quando o app reinicia.
const limitador = criarLimitador();

export async function POST(req: Request): Promise<Response> {
  const negado = exigirJson(req);
  if (negado) return negado;
  const corpo: unknown = await req.json().catch(() => null);
  const r = await processarEntrada(corpo, ipCliente(req.headers.get("x-forwarded-for")), process.env, {
    agoraMs: Date.now(),
    limitador,
    esperar: (ms) => new Promise((ok) => setTimeout(ok, ms)),
  });
  const headers = new Headers({ "Cache-Control": "no-store" });
  if (r.setCookie) headers.append("Set-Cookie", r.setCookie);
  return Response.json(r.corpo, { status: r.status, headers });
}
