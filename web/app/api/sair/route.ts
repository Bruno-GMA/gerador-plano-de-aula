import { cookieApagado, exigirJson } from "@/lib/auth";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export function POST(req: Request): Response {
  const negado = exigirJson(req);
  if (negado) return negado;
  return Response.json({ ok: true }, { headers: { "Set-Cookie": cookieApagado(process.env), "Cache-Control": "no-store" } });
}
