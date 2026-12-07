/**
 * Período do plano semanal. As datas seguem o valor do `<input type="date">`: "AAAA-MM-DD", ou "" quando vazio.
 * Todas as contas são em UTC, para o fuso da professora não mudar o dia.
 */

export type Periodo = { inicio: string; fim: string; fimManual: boolean };

export const PERIODO_VAZIO: Periodo = { inicio: "", fim: "", fimManual: false };

const DIA_MS = 86_400_000;
export const MSG_FIM_ANTES = "O fim é antes do início";
export const MSG_INTERVALO_LONGO = "O plano semanal costuma cobrir uma semana.";
export const MSG_ANO = "Confira o ano das datas";
/** Limites dos campos e da validação: um ano digitado com 2 dígitos vira "0026" no input. */
export const DATA_MIN = "2000-01-01";
export const DATA_MAX = "2099-12-31";

// Date.UTC leria os anos 0–99 como 1900–1999; setUTCFullYear não.
function utc(iso: string): number {
  const [a, m, d] = iso.split("-").map(Number);
  return new Date(0).setUTCFullYear(a, m - 1, d);
}

function iso(ms: number): string {
  const dt = new Date(ms);
  const p = (n: number, w = 2) => String(n).padStart(w, "0");
  return `${p(dt.getUTCFullYear(), 4)}-${p(dt.getUTCMonth() + 1)}-${p(dt.getUTCDate())}`;
}

/** Segunda a sexta: a sexta da mesma semana. Sábado e domingo: a sexta seguinte. */
export function sextaDaSemana(data: string): string {
  const ms = utc(data);
  const dia = new Date(ms).getUTCDay(); // 0 = domingo, 6 = sábado
  const ate = dia === 6 ? 6 : 5 - dia;
  return iso(ms + ate * DIA_MS);
}

function ddmm(data: string): string {
  const [, m, d] = data.split("-");
  return `${d}/${m}`;
}

export function formatarPeriodo(inicio: string, fim: string): string {
  return `${ddmm(inicio)} a ${ddmm(fim)}`;
}

export function mudarInicio(p: Periodo, inicio: string): Periodo {
  if (p.fimManual) return { ...p, inicio };
  return { inicio, fim: inicio ? sextaDaSemana(inicio) : "", fimManual: false };
}

export function mudarFim(p: Periodo, fim: string): Periodo {
  return { ...p, fim, fimManual: fim !== "" };
}

export function checarPeriodo(p: Periodo): { erro?: string; aviso?: string } {
  const foraDoAno = (d: string) => d !== "" && (d < DATA_MIN || d > DATA_MAX);
  if (foraDoAno(p.inicio) || foraDoAno(p.fim)) return { erro: MSG_ANO };
  if (!p.inicio || !p.fim) return {};
  if (p.fim < p.inicio) return { erro: MSG_FIM_ANTES };
  if ((utc(p.fim) - utc(p.inicio)) / DIA_MS > 14) return { aviso: MSG_INTERVALO_LONGO };
  return {};
}

/** Texto enviado ao servidor; "" enquanto o período estiver incompleto ou inválido. */
export function periodoTexto(p: Periodo): string {
  if (!p.inicio || !p.fim || checarPeriodo(p).erro) return "";
  return formatarPeriodo(p.inicio, p.fim);
}
