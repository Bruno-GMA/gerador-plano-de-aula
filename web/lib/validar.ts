import type { ModeloPlano } from "./templates";

export type EntradaGeracao = { template: string; turma: string; etapa?: string; periodo?: string; texto: string };
export type Avaliacao = { log_id: number; usable: boolean; difficulty: number; comment?: string };

export const TEXTO_MAX = 4000;
export const COMENTARIO_MAX = 1000;
export const PERIODO_MAX = 60;

// Caracteres de controle (exceto tab e quebra de linha) não têm uso aqui e quebram argv/subprocesso.
const CONTROLE = /[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/;

type Resultado<K extends string, T> = ({ ok: true } & Record<K, T>) | { ok: false; erro: string };

const texto = (v: unknown): v is string => typeof v === "string" && v.trim().length > 0;

export function validarGeracao(body: unknown, modelos: ModeloPlano[]): Resultado<"entrada", EntradaGeracao> {
  if (!body || typeof body !== "object") return { ok: false, erro: "Pedido inválido." };
  const b = body as Record<string, unknown>;
  const modelo = modelos.find((m) => m.nome === b.template);
  if (!modelo) return { ok: false, erro: "Modelo de plano desconhecido." };
  if (typeof b.turma !== "string" || !modelo.turmas.includes(b.turma)) return { ok: false, erro: "Turma inválida." };
  if (!texto(b.texto)) return { ok: false, erro: "Escreva como pensou a aula." };
  if (b.texto.length > TEXTO_MAX) return { ok: false, erro: `O texto passa de ${TEXTO_MAX} caracteres.` };
  if (CONTROLE.test(b.texto)) return { ok: false, erro: "O texto tem caracteres inválidos." };
  const entrada: EntradaGeracao = { template: modelo.nome, turma: b.turma, texto: b.texto };
  if (modelo.entradas.includes("etapa")) {
    if (typeof b.etapa !== "string" || !modelo.etapas?.includes(b.etapa)) return { ok: false, erro: "Etapa inválida." };
    entrada.etapa = b.etapa;
  }
  if (modelo.entradas.includes("periodo")) {
    if (!texto(b.periodo)) return { ok: false, erro: "Informe o período." };
    if (b.periodo.length > PERIODO_MAX || CONTROLE.test(b.periodo)) return { ok: false, erro: "Período inválido." };
    entrada.periodo = b.periodo.trim();
  }
  return { ok: true, entrada };
}

export function validarAvaliacao(body: unknown): Resultado<"avaliacao", Avaliacao> {
  if (!body || typeof body !== "object") return { ok: false, erro: "Pedido inválido." };
  const b = body as Record<string, unknown>;
  if (!Number.isInteger(b.log_id) || (b.log_id as number) <= 0) return { ok: false, erro: "Geração inválida." };
  if (typeof b.usable !== "boolean") return { ok: false, erro: "Diga se deu para usar o plano." };
  if (!Number.isInteger(b.difficulty) || (b.difficulty as number) < 1 || (b.difficulty as number) > 5)
    return { ok: false, erro: "O esforço vai de 1 a 5." };
  if (b.comment !== undefined && (typeof b.comment !== "string" || b.comment.length > COMENTARIO_MAX))
    return { ok: false, erro: `O comentário passa de ${COMENTARIO_MAX} caracteres.` };
  if (typeof b.comment === "string" && CONTROLE.test(b.comment))
    return { ok: false, erro: "O comentário tem caracteres inválidos." };
  const avaliacao: Avaliacao = { log_id: b.log_id as number, usable: b.usable, difficulty: b.difficulty as number };
  if (typeof b.comment === "string" && b.comment.trim()) avaliacao.comment = b.comment.trim();
  return { ok: true, avaliacao };
}
