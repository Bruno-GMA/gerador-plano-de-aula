import { extrairParcial, parseParcial, type Parcial } from "./parcial";
import type { ModeloPlano } from "./templates";

export type Fase = "ociosa" | "recuperando" | "escrevendo" | "pronta" | "falhou";

export type PlanoFinal = {
  template_id: string;
  cabecalho: Record<string, string>;
  habilidades: { codigo: string; descricao_oficial: string }[];
  campos: { campo: string; rotulo: string; texto: string; aparado?: boolean }[];
};

/** Eventos do NDJSON de `/api/gerar` (ver plano/gerar.py --stream-json). */
export type EventoGerar =
  | { tipo: "candidatas"; habilidades: { codigo: string; descricao_oficial: string }[] }
  | { tipo: "trecho"; texto: string }
  | { tipo: "fim"; status: string; log_id: number | null; plano: PlanoFinal | null; erro: string };

export type Acao =
  | EventoGerar
  | { tipo: "iniciar"; modelo: ModeloPlano }
  | { tipo: "falha"; erro: string }
  | { tipo: "copiado"; chave: string };

export type EstadoGeracao = {
  fase: Fase;
  modelo?: ModeloPlano;
  bruto: string;
  descricoes: Record<string, string>;
  parcial: Parcial;
  campoAtivo?: string;
  plano?: PlanoFinal;
  logId?: number | null;
  erro?: string;
  /** Chaves já copiadas: "habilidade:<codigo>" ou o nome do campo. */
  copiados: string[];
};

export const MSG_SEM_CANDIDATAS = "Descreva um pouco mais a aula: gênero textual, atividades.";
export const MSG_ERRO = "Não foi possível gerar o plano. Tente de novo.";

export const ESTADO_INICIAL: EstadoGeracao = {
  fase: "ociosa",
  bruto: "",
  descricoes: {},
  parcial: { habilidades: [], campos: {} },
  copiados: [],
};

/** O campo que está sendo escrito: o último do modelo que já tem texto (ou as habilidades, antes deles). */
function ativo(parcial: Parcial, modelo: ModeloPlano): string | undefined {
  const comTexto = modelo.campos.filter((c) => c.campo in parcial.campos);
  if (comTexto.length) return comTexto[comTexto.length - 1].campo;
  return parcial.habilidades.length ? "habilidades" : undefined;
}

export function reduzir(e: EstadoGeracao, a: Acao): EstadoGeracao {
  switch (a.tipo) {
    case "iniciar":
      return { ...ESTADO_INICIAL, fase: "recuperando", modelo: a.modelo };
    case "candidatas":
      return {
        ...e,
        descricoes: Object.fromEntries(a.habilidades.map((h) => [h.codigo, h.descricao_oficial])),
      };
    case "trecho": {
      if (!e.modelo) return e;
      const bruto = e.bruto + a.texto;
      const parcial = extrairParcial(parseParcial(bruto), e.modelo);
      return { ...e, fase: "escrevendo", bruto, parcial, campoAtivo: ativo(parcial, e.modelo) };
    }
    case "fim":
      if (a.status === "ok" && a.plano)
        return { ...e, fase: "pronta", plano: a.plano, logId: a.log_id, campoAtivo: undefined };
      return {
        ...e,
        fase: "falhou",
        logId: a.log_id,
        campoAtivo: undefined,
        erro: a.status === "sem_candidatas" ? MSG_SEM_CANDIDATAS : MSG_ERRO,
      };
    case "falha":
      return { ...e, fase: "falhou", campoAtivo: undefined, erro: a.erro };
    case "copiado":
      if (e.fase !== "pronta" || e.copiados.includes(a.chave)) return e;
      return { ...e, copiados: [...e.copiados, a.chave] };
  }
}
