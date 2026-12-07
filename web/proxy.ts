import type { NextRequest } from "next/server";
import { NextResponse } from "next/server";
import { decidirRota } from "@/lib/auth";
import { SESSAO_COOKIE } from "@/lib/sessao";

export function proxy(request: NextRequest) {
  const d = decidirRota(
    request.nextUrl.pathname,
    request.nextUrl.search,
    request.cookies.get(SESSAO_COOKIE)?.value,
    process.env,
    Date.now(),
  );
  if (d.tipo === "redirecionar") return NextResponse.redirect(new URL(d.para, request.url));
  if (d.tipo === "erro") return NextResponse.json({ erro: d.erro }, { status: d.status });
  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/static|favicon.ico).*)"],
};
