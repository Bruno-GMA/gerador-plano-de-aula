import { recusa } from "@/lib/auth";
import { modelos } from "@/lib/modelos";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export function GET(req: Request): Response {
  return recusa(req.headers.get("authorization")) ?? Response.json(modelos());
}
