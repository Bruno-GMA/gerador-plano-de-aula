import { recusa } from "@/lib/auth";
import { config } from "@/lib/config";
import { iniciarGeracao } from "@/lib/gerador";
import { modelos } from "@/lib/modelos";
import { validarGeracao } from "@/lib/validar";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(req: Request): Promise<Response> {
  const negado = recusa(req.headers.get("authorization"));
  if (negado) return negado;
  const corpo: unknown = await req.json().catch(() => null);
  const v = validarGeracao(corpo, modelos());
  if (!v.ok) return Response.json({ erro: v.erro }, { status: 400 });
  const stream = iniciarGeracao(v.entrada, config());
  if (!stream) return Response.json({ erro: "Já existe um plano sendo gerado. Aguarde terminar." }, { status: 409 });
  return new Response(stream, {
    headers: { "Content-Type": "application/x-ndjson; charset=utf-8", "Cache-Control": "no-store", "X-Accel-Buffering": "no" },
  });
}
