/**
 * Log do servidor: uma linha JSON por evento, no stdout/stderr do contêiner (o que o Easypanel mostra).
 * Nunca registrar o texto da professora nem o comentário dela (CLAUDE.md §7): esses ficam só no SQLite de logs.
 */
export type Nivel = "info" | "aviso" | "erro";

export function registrar(nivel: Nivel, evento: string, campos: Record<string, unknown> = {}): void {
  const linha = JSON.stringify({ ts: new Date().toISOString(), nivel, evento, ...campos });
  if (nivel === "erro") console.error(linha);
  else if (nivel === "aviso") console.warn(linha);
  else console.log(linha);
}
