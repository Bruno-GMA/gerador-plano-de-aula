export type Limitador = {
  bloqueado(ip: string, agoraMs: number): boolean;
  registrarErro(ip: string, agoraMs: number): void;
  zerar(ip: string): void;
};

/** Contador em memória: guarda os instantes de erro por IP e descarta os mais velhos que a janela. */
export function criarLimitador(max = 5, janelaMs = 15 * 60_000): Limitador {
  const erros = new Map<string, number[]>();
  const recentes = (ip: string, agoraMs: number) => {
    const lista = (erros.get(ip) ?? []).filter((t) => agoraMs - t <= janelaMs);
    if (lista.length) erros.set(ip, lista);
    else erros.delete(ip);
    return lista;
  };
  return {
    bloqueado: (ip, agoraMs) => recentes(ip, agoraMs).length >= max,
    registrarErro(ip, agoraMs) {
      erros.set(ip, [...recentes(ip, agoraMs), agoraMs]);
    },
    zerar: (ip) => void erros.delete(ip),
  };
}
