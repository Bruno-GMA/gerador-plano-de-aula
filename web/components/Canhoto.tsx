"use client";

import { useState } from "react";

type Props = { logId: number };

/** O canhoto do cartão: a avaliação, depois de colar tudo no sistema da rede. */
export function Canhoto({ logId }: Props) {
  const [usavel, setUsavel] = useState<boolean | null>(null);
  const [esforco, setEsforco] = useState<number | null>(null);
  const [comentario, setComentario] = useState("");
  const [estado, setEstado] = useState<"editando" | "enviando" | "enviada">("editando");
  const [erro, setErro] = useState("");

  async function enviar(ev: React.FormEvent) {
    ev.preventDefault();
    if (usavel === null || esforco === null) return;
    setEstado("enviando");
    setErro("");
    try {
      const r = await fetch("/api/avaliar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ log_id: logId, usable: usavel, difficulty: esforco, comment: comentario || undefined }),
      });
      if (!r.ok) throw new Error(((await r.json().catch(() => ({}))) as { erro?: string }).erro);
      setEstado("enviada");
    } catch (e) {
      setErro((e as Error).message || "Não foi possível enviar. Tente de novo.");
      setEstado("editando");
    }
  }

  if (estado === "enviada")
    return (
      <section className="canhoto enviado" aria-live="polite">
        <h2>Avaliação registrada</h2>
        <p>Obrigado. Isso ajuda a melhorar os próximos planos.</p>
      </section>
    );

  return (
    <form className="canhoto" onSubmit={enviar} aria-labelledby="titulo-canhoto">
      <h2 id="titulo-canhoto">Depois de colar tudo no sistema, avalie este plano</h2>
      <fieldset className="escolha">
        <legend>Deu para usar?</legend>
        {([["Sim", true], ["Não", false]] as const).map(([r, v]) => (
          <label key={r}>
            <input type="radio" name="usavel" checked={usavel === v} onChange={() => setUsavel(v)} />
            <span>{r}</span>
          </label>
        ))}
      </fieldset>
      <fieldset className="escolha esforco">
        <legend>Quanto esforço para usar?</legend>
        {[1, 2, 3, 4, 5].map((n) => (
          <label key={n}>
            <input type="radio" name="esforco" checked={esforco === n} onChange={() => setEsforco(n)} />
            <span>{n}</span>
          </label>
        ))}
        <p className="escala">1 = quase nenhum · 5 = muito</p>
      </fieldset>
      <label className="campo comentario">
        <span>Comentário (opcional)</span>
        <textarea value={comentario} onChange={(e) => setComentario(e.target.value)} maxLength={1000} rows={2} />
      </label>
      <div className="acoes">
        <button type="submit" className="enviar" disabled={usavel === null || esforco === null || estado === "enviando"}>
          {estado === "enviando" ? "Enviando…" : "Enviar avaliação"}
        </button>
        {erro && <p className="erro" role="alert">{erro}</p>}
      </div>
    </form>
  );
}
