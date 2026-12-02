import type { ModeloPlano } from "./templates";

const PONTUACAO = "{}[],:";

/** Início de cada token (string, pontuação ou literal), para recuar um token de cada vez. */
function iniciosDeTokens(texto: string): number[] {
  const inicios: number[] = [];
  let i = 0;
  while (i < texto.length) {
    const c = texto[i];
    if (/\s/.test(c)) {
      i++;
      continue;
    }
    inicios.push(i);
    if (c === '"') {
      i++;
      while (i < texto.length && texto[i] !== '"') i += texto[i] === "\\" ? 2 : 1;
      i++;
    } else if (PONTUACAO.includes(c)) {
      i++;
    } else {
      while (i < texto.length && !/\s/.test(texto[i]) && !PONTUACAO.includes(texto[i]) && texto[i] !== '"') i++;
    }
  }
  return inicios;
}

/** Fecha string, arrays e objetos abertos; descarta um escape cortado no fim da string. */
function fechar(prefixo: string): string {
  const pilha: string[] = [];
  let emString = false;
  for (let i = 0; i < prefixo.length; i++) {
    const c = prefixo[i];
    if (emString) {
      if (c === "\\") i++;
      else if (c === '"') emString = false;
    } else if (c === '"') emString = true;
    else if (c === "{") pilha.push("}");
    else if (c === "[") pilha.push("]");
    else if (c === "}" || c === "]") pilha.pop();
  }
  let s = prefixo;
  if (emString) s = s.replace(/\\(u[0-9a-fA-F]{0,3})?$/, "") + '"';
  return s.trimEnd() + pilha.reverse().join("");
}

function tentar(s: string): { ok: true; valor: unknown } | { ok: false } {
  try {
    return { ok: true, valor: JSON.parse(s) };
  } catch {
    return { ok: false };
  }
}

/** Lê um JSON que ainda está chegando: devolve o maior prefixo legível, ou `null` se nada for legível. */
export function parseParcial(texto: string): unknown | null {
  if (!texto.trim()) return null;
  const completo = tentar(texto);
  if (completo.ok) return completo.valor;
  const inicios = iniciosDeTokens(texto);
  let corte = texto.length;
  for (let k = inicios.length; k >= 1; k--) {
    const r = tentar(fechar(texto.slice(0, corte)));
    if (r.ok) return r.valor;
    corte = inicios[k - 1];
  }
  return null;
}

export type Parcial = { habilidades: string[]; campos: Record<string, string> };

export function extrairParcial(obj: unknown, modelo: ModeloPlano): Parcial {
  const r: Parcial = { habilidades: [], campos: {} };
  if (!obj || typeof obj !== "object" || Array.isArray(obj)) return r;
  const o = obj as Record<string, unknown>;
  if (Array.isArray(o.habilidades)) r.habilidades = o.habilidades.filter((h): h is string => typeof h === "string");
  for (const { campo } of modelo.campos) {
    if (typeof o[campo] === "string") r.campos[campo] = o[campo] as string;
  }
  return r;
}
