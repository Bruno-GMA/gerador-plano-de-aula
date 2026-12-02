"use client";

import { CircleAlert } from "lucide-react";
import type { Acao, EstadoGeracao } from "@/lib/estado";
import type { ModeloPlano } from "@/lib/templates";
import { BotaoCopiar } from "./BotaoCopiar";
import { formatarTempo } from "./Formulario";

type Props = {
  modelo: ModeloPlano;
  estado: EstadoGeracao;
  /** Pares [rótulo, valor] do cabeçalho: turma e etapa/período. */
  celulas: [string, string][];
  segundos: number;
  despachar: (a: Acao) => void;
  onTentarDeNovo: () => void;
};

type Segmento = "vazio" | "escrevendo" | "ativo" | "pronto" | "copiado";

/** O plano como um cartão segmentado: cada campo é um segmento rotulado; o que está sendo escrito acende. */
export function Cartao({ modelo, estado, celulas, segundos, despachar, onTentarDeNovo }: Props) {
  const pronta = estado.fase === "pronta" && estado.plano;
  const gerando = estado.fase === "recuperando" || estado.fase === "escrevendo";
  // durante a geração o cartão mostra o modelo que está sendo gerado, não o que o formulário mostra agora
  const m = (gerando || pronta || estado.fase === "falhou") && estado.modelo ? estado.modelo : modelo;

  const habilidades = pronta
    ? estado.plano!.habilidades
    : estado.parcial.habilidades.map((c) => ({ codigo: c, descricao_oficial: estado.descricoes[c] ?? "" }));
  const finalDe = (campo: string) => (pronta ? estado.plano!.campos.find((c) => c.campo === campo) : undefined);
  const textoDe = (campo: string) => (pronta ? (finalDe(campo)?.texto ?? "") : (estado.parcial.campos[campo] ?? ""));
  const vazioDe = (campo: string) => {
    if (gerando) return "Aguardando…";
    const limite = m.limites?.[campo];
    return limite ? `Até ${limite} caracteres.` : m.alvo ? `Cerca de ${m.alvo} caracteres.` : "Aparece aqui quando o plano for gerado.";
  };

  const total = habilidades.length + m.campos.length;
  const copiados = estado.copiados.length;

  const segmento = (chave: string, temTexto: boolean): Segmento => {
    if (pronta) return estado.copiados.includes(chave) ? "copiado" : "pronto";
    if (gerando && estado.campoAtivo === chave) return "ativo";
    return temTexto ? "escrevendo" : "vazio";
  };

  const status =
    estado.fase === "recuperando"
      ? `Procurando habilidades · ${formatarTempo(segundos)}`
      : estado.fase === "escrevendo"
        ? `Escrevendo · ${formatarTempo(segundos)}`
        : pronta
          ? `Pronto · copiados ${copiados} de ${total}`
          : estado.fase === "falhou"
            ? "Não gerado"
            : "Aguardando";

  return (
    <article className="cartao" aria-busy={gerando} aria-label={`Plano ${m.tipo}`}>
      <header className="cartao-topo">
        <h2>Plano {m.tipo === "Semanal" ? "semanal" : `de ${m.tipo}`}</h2>
        <dl className="celulas">
          {celulas.map(([rotulo, valor]) => (
            <div key={rotulo}>
              <dt>{rotulo}</dt>
              <dd>{valor || "—"}</dd>
            </div>
          ))}
        </dl>
        <p className="status" data-fase={estado.fase} aria-live="polite">
          {status}
        </p>
      </header>

      {estado.fase === "falhou" ? (
        <div className="falha" role="alert">
          <CircleAlert aria-hidden size={28} strokeWidth={2} />
          <p>{estado.erro}</p>
          <button type="button" className="secundario" onClick={onTentarDeNovo}>
            Tentar de novo
          </button>
        </div>
      ) : (
        <div className="segmentos">
          <section className="segmento habilidades" data-estado={segmento("habilidades", habilidades.length > 0)}>
            <h3>{m.rotuloHabilidades}</h3>
            {habilidades.length === 0 ? (
              <p className="vazio">
                {estado.fase === "ociosa"
                  ? "Os códigos da BNCC aparecem aqui, com a descrição oficial."
                  : "Escolhendo entre as habilidades do ano…"}
              </p>
            ) : (
              <ul>
                {habilidades.map((h) => {
                  const chave = `habilidade:${h.codigo}`;
                  return (
                    <li key={h.codigo} data-estado={segmento(chave, true)}>
                      <code>{h.codigo}</code>
                      <p>{h.descricao_oficial}</p>
                      <BotaoCopiar
                        texto={h.codigo}
                        rotulo={`o código ${h.codigo}`}
                        ativo={!!pronta}
                        copiado={estado.copiados.includes(chave)}
                        onCopiado={() => despachar({ tipo: "copiado", chave })}
                      />
                    </li>
                  );
                })}
              </ul>
            )}
          </section>

          {m.campos.map(({ campo, rotulo }) => {
            const texto = textoDe(campo);
            const limite = m.limites?.[campo];
            const aparado = finalDe(campo)?.aparado;
            return (
              <section key={campo} className="segmento" data-estado={segmento(campo, texto.length > 0)}>
                <div className="segmento-topo">
                  <h3>{rotulo}</h3>
                  {texto && (
                    <BotaoCopiar
                    texto={texto}
                    rotulo={rotulo}
                    ativo={!!pronta && texto.length > 0}
                    copiado={estado.copiados.includes(campo)}
                      onCopiado={() => despachar({ tipo: "copiado", chave: campo })}
                    />
                  )}
                </div>
                {texto ? <p className="texto">{texto}</p> : <p className="vazio">{vazioDe(campo)}</p>}
                {pronta && texto && (
                  <p className="contagem">
                    <span>{limite ? `${texto.length}/${limite} caracteres` : `${texto.length} caracteres`}</span>
                    {aparado && <span className="cortado">Cortado no limite: confira o fim da frase</span>}
                  </p>
                )}
              </section>
            );
          })}
        </div>
      )}
    </article>
  );
}
