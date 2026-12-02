import type { NextRequest } from "next/server";
import { NextResponse } from "next/server";
import { recusa } from "@/lib/auth";

export function proxy(request: NextRequest) {
  return recusa(request.headers.get("authorization")) ?? NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/static|favicon.ico).*)"],
};
