import { recusa } from "@/lib/auth";
import { config } from "@/lib/config";
import { registrarAvaliacao } from "@/lib/gerador";
import { validarAvaliacao } from "@/lib/validar";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(req: Request): Promise<Response> {
  const negado = recusa(req.headers.get("authorization"));
  if (negado) return negado;
  const corpo: unknown = await req.json().catch(() => null);
  const v = validarAvaliacao(corpo);
  if (!v.ok) return Response.json({ erro: v.erro }, { status: 400 });
  const r = await registrarAvaliacao(v.avaliacao, config());
  return r.ok ? Response.json({ ok: true }) : Response.json({ erro: r.erro }, { status: 500 });
}
