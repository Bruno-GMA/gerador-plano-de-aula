/** Roda uma vez quando o servidor Next.js sobe (ver lib/diagnostico.ts). */
export async function register(): Promise<void> {
  if (process.env.NEXT_RUNTIME !== "nodejs") return;
  const [{ config }, { verificarNaPartida }] = await Promise.all([import("./lib/config"), import("./lib/diagnostico")]);
  // sem await: o llama-server pode estar carregando o modelo, e o app não deve esperar por ele para subir
  void verificarNaPartida(config());
}
