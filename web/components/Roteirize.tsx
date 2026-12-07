"use client";

import { LogOut } from "lucide-react";
import { useEffect, useReducer, useState } from "react";
import { PERIODO_VAZIO, periodoTexto } from "@/lib/periodo";
import { ESTADO_INICIAL, MSG_ERRO, reduzir, type EventoGerar } from "@/lib/estado";
import type { ModeloPlano } from "@/lib/templates";
import { Canhoto } from "./Canhoto";
import { Cartao } from "./Cartao";
import { Formulario, type DadosFormulario } from "./Formulario";

function padroes(m: ModeloPlano, texto = ""): DadosFormulario {
  return { template: m.nome, turma: m.turmas[0], etapa: m.etapas?.[0] ?? "", periodo: PERIODO_VAZIO, texto };
}

export function Roteirize({ modelos }: { modelos: ModeloPlano[] }) {
  const [dados, setDados] = useState<DadosFormulario>(() => padroes(modelos[0]));
  const [estado, despachar] = useReducer(reduzir, ESTADO_INICIAL);
  const [inicio, setInicio] = useState<number | null>(null);
  const [segundos, setSegundos] = useState(0);
  const modelo = modelos.find((m) => m.nome === dados.template) ?? modelos[0];
  const ocupado = estado.fase === "recuperando" || estado.fase === "escrevendo";

  useEffect(() => {
    if (!ocupado || inicio === null) return;
    const t = setInterval(() => setSegundos(Math.floor((Date.now() - inicio) / 1000)), 500);
    return () => clearInterval(t);
  }, [ocupado, inicio]);

  function mudar(novo: DadosFormulario) {
    if (novo.template !== dados.template) {
      const m = modelos.find((x) => x.nome === novo.template) ?? modelos[0];
      setDados({ ...padroes(m, novo.texto), turma: m.turmas.includes(novo.turma) ? novo.turma : m.turmas[0] });
    } else setDados(novo);
  }

  async function gerar() {
    despachar({ tipo: "iniciar", modelo });
    setInicio(Date.now());
    setSegundos(0);
    const corpo: Record<string, string> = { template: modelo.nome, turma: dados.turma, texto: dados.texto };
    if (modelo.entradas.includes("etapa")) corpo.etapa = dados.etapa;
    if (modelo.entradas.includes("periodo")) corpo.periodo = periodoTexto(dados.periodo);
    try {
      const r = await fetch("/api/gerar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(corpo),
      });
      if (!r.ok || !r.body) {
        const erro = ((await r.json().catch(() => ({}))) as { erro?: string }).erro;
        despachar({ tipo: "falha", erro: erro ?? MSG_ERRO });
        return;
      }
      const leitor = r.body.pipeThrough(new TextDecoderStream()).getReader();
      let resto = "";
      let terminou = false;
      for (;;) {
        const { value, done } = await leitor.read();
        if (done) break;
        const linhas = (resto + value).split("\n");
        resto = linhas.pop() ?? "";
        for (const linha of linhas) {
          if (!linha.trim()) continue;
          const evento = JSON.parse(linha) as EventoGerar;
          if (evento.tipo === "fim") terminou = true;
          despachar(evento);
        }
      }
      if (!terminou) despachar({ tipo: "falha", erro: MSG_ERRO });
    } catch {
      despachar({ tipo: "falha", erro: "Sem conexão com o servidor. Confira a internet e tente de novo." });
    }
  }

  async function sair() {
    // Mesmo se a rede falhar, segue para /entrar: sem cookie válido o proxy pede login de novo.
    await fetch("/api/sair", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }).catch(() => null);
    // Recarga completa de propósito: descarta o estado da tela e passa pelo proxy.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    location.assign("/entrar");
  }

  const celulas: [string, string][] = estado.plano
    ? Object.entries(estado.plano.cabecalho)
    : [
        ["Turma", dados.turma],
        modelo.entradas.includes("etapa") ? ["Etapa", dados.etapa] : ["Período", periodoTexto(dados.periodo)],
      ];

  return (
    <div className="pagina">
      <header className="topo">
        <h1>Roteirize</h1>
        <p>Língua Portuguesa · 6º e 7º ano</p>
        <button type="button" className="sair" onClick={sair} disabled={ocupado}>
          <LogOut aria-hidden size={16} strokeWidth={2.25} />
          Sair
        </button>
      </header>
      <main className="mesa">
        <Formulario
          modelos={modelos}
          dados={dados}
          onMudar={mudar}
          onGerar={gerar}
          ocupado={ocupado}
          temPlano={estado.fase === "pronta"}
        />
        <div className="coluna-plano">
          <Cartao
            modelo={modelo}
            estado={estado}
            celulas={celulas}
            segundos={segundos}
            despachar={despachar}
            onTentarDeNovo={gerar}
          />
          {estado.fase === "pronta" && typeof estado.logId === "number" && (
            <Canhoto key={estado.logId} logId={estado.logId} />
          )}
        </div>
      </main>
      <footer className="rodape">
        Habilidades da BNCC:{" "}
        <a href="https://github.com/bncc-dev/bncc-dados" target="_blank" rel="noreferrer">
          bncc.dev (mantido pela Profy)
        </a>
        , licença CC BY 4.0.
      </footer>
    </div>
  );
}
