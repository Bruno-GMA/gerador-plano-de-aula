"use client";

import { ChevronDown } from "lucide-react";
import { DATA_MAX, DATA_MIN, checarPeriodo, mudarFim, mudarInicio, periodoTexto, type Periodo } from "@/lib/periodo";
import type { ModeloPlano } from "@/lib/templates";

export type DadosFormulario = { template: string; turma: string; etapa: string; periodo: Periodo; texto: string };

type Props = {
  modelos: ModeloPlano[];
  dados: DadosFormulario;
  onMudar: (d: DadosFormulario) => void;
  onGerar: () => void;
  ocupado: boolean;
  /** Já existe um plano pronto na tela: o amarelo fica para o que falta copiar. */
  temPlano: boolean;
};

export const TEXTO_MAX = 4000;

export function Formulario({ modelos, dados, onMudar, onGerar, ocupado, temPlano }: Props) {
  const modelo = modelos.find((m) => m.nome === dados.template) ?? modelos[0];
  const muda = (campo: "template" | "turma" | "etapa" | "texto") => (ev: { target: { value: string } }) =>
    onMudar({ ...dados, [campo]: ev.target.value });
  const pronto =
    dados.texto.trim().length > 0 &&
    (!modelo.entradas.includes("periodo") || periodoTexto(dados.periodo) !== "");
  const checagem = checarPeriodo(dados.periodo);

  return (
    <form
      className="formulario"
      onSubmit={(ev) => {
        ev.preventDefault();
        if (pronto && !ocupado) onGerar();
      }}
    >
      <fieldset className="modelos" disabled={ocupado}>
        <legend>Modelo de plano</legend>
        {modelos.map((m) => (
          <label key={m.nome} className="opcao">
            <input type="radio" name="template" value={m.nome} checked={m.nome === modelo.nome} onChange={muda("template")} />
            <span>
              <b>{m.tipo}</b>
              <small>{m.nome.includes("neopolis") ? "Neópolis" : m.nome.includes("penedo") ? "Penedo" : m.id}</small>
            </span>
          </label>
        ))}
      </fieldset>

      <div className="linha">
        <label className="campo">
          <span>Turma</span>
          <span className="select">
            <select value={dados.turma} onChange={muda("turma")} disabled={ocupado}>
              {modelo.turmas.map((t) => (
                <option key={t}>{t}</option>
              ))}
            </select>
            <ChevronDown aria-hidden size={18} strokeWidth={2.25} />
          </span>
        </label>
        {modelo.entradas.includes("etapa") && (
          <label className="campo">
            <span>Etapa</span>
            <span className="select">
              <select value={dados.etapa} onChange={muda("etapa")} disabled={ocupado}>
                {modelo.etapas?.map((e) => (
                  <option key={e}>{e}</option>
                ))}
              </select>
              <ChevronDown aria-hidden size={18} strokeWidth={2.25} />
            </span>
          </label>
        )}
        {modelo.entradas.includes("periodo") && (
          <fieldset className="periodo" disabled={ocupado}>
            <legend>Período</legend>
            <label className="campo">
              <span>Início</span>
              <input
                type="date"
                value={dados.periodo.inicio}
                min={DATA_MIN}
                max={DATA_MAX}
                onChange={(ev) => onMudar({ ...dados, periodo: mudarInicio(dados.periodo, ev.target.value) })}
              />
            </label>
            <label className="campo">
              <span>Fim</span>
              <input
                type="date"
                value={dados.periodo.fim}
                min={dados.periodo.inicio >= DATA_MIN ? dados.periodo.inicio : DATA_MIN}
                max={DATA_MAX}
                onChange={(ev) => onMudar({ ...dados, periodo: mudarFim(dados.periodo, ev.target.value) })}
                aria-invalid={checagem.erro ? true : undefined}
                aria-describedby={checagem.erro || checagem.aviso ? "periodo-msg" : undefined}
              />
            </label>
            {checagem.erro && (
              <p id="periodo-msg" role="alert" className="erro-campo">
                {checagem.erro}
              </p>
            )}
            {!checagem.erro && checagem.aviso && (
              <p id="periodo-msg" className="nota">
                {checagem.aviso}
              </p>
            )}
          </fieldset>
        )}
      </div>

      <label className="campo texto">
        <span>{modelo.rotuloTexto}</span>
        <textarea
          value={dados.texto}
          onChange={muda("texto")}
          maxLength={TEXTO_MAX}
          rows={10}
          disabled={ocupado}
          placeholder="Escreva do seu jeito: o que quer trabalhar, com que textos, que atividades e como vai avaliar."
          aria-describedby="aviso-nomes"
        />
      </label>
      <p id="aviso-nomes" className="aviso">
        Não escreva nomes de alunos.
      </p>

      <button
        type="submit"
        className={temPlano && !ocupado ? "gerar secundario" : "gerar"}
        disabled={!pronto || ocupado}
        aria-live="polite"
      >
        {ocupado ? "Gerando…" : temPlano ? "Gerar outro plano" : "Gerar plano"}
      </button>
      {ocupado && <p className="nota">Leva cerca de um minuto. Os campos aparecem ao lado conforme ficam prontos.</p>}
    </form>
  );
}

export function formatarTempo(s: number): string {
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}
