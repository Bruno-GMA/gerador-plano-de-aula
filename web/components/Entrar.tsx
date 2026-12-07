"use client";

import { useRef, useState, type FormEvent } from "react";

const MSG_REDE = "Sem conexão com o servidor. Confira a internet e tente de novo.";
const MSG_ERRO = "Não deu para entrar agora. Tente de novo.";

export function Entrar({ volta }: { volta: string }) {
  const [usuario, setUsuario] = useState("");
  const [senha, setSenha] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  // Só o 401 diz que os campos estão errados; 429, 500 e rede não marcam os campos.
  const [recusado, setRecusado] = useState(false);
  const campoSenha = useRef<HTMLInputElement>(null);

  async function entrar(ev: FormEvent<HTMLFormElement>) {
    ev.preventDefault();
    if (enviando) return;
    setEnviando(true);
    setErro(null);
    setRecusado(false);
    try {
      const r = await fetch("/api/entrar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ usuario, senha }),
      });
      if (r.ok) {
        // Continua "Entrando…" até a outra página carregar.
        location.assign(volta);
        return;
      }
      const corpo = (await r.json().catch(() => ({}))) as { erro?: string };
      setErro(corpo.erro ?? MSG_ERRO);
      setRecusado(r.status === 401);
    } catch {
      setErro(MSG_REDE);
    }
    // Errou: a senha some e o cursor volta para ela; o usuário fica.
    setSenha("");
    setEnviando(false);
    requestAnimationFrame(() => campoSenha.current?.focus());
  }

  return (
    <form className="entrar" onSubmit={entrar} aria-label="Entrar no Roteirize">
      <label className="campo">
        <span>Usuário</span>
        <input
          name="usuario"
          autoComplete="username"
          autoCapitalize="none"
          spellCheck={false}
          autoFocus
          required
          value={usuario}
          onChange={(e) => setUsuario(e.target.value)}
          disabled={enviando}
          aria-invalid={recusado || undefined}
        />
      </label>
      <label className="campo">
        <span>Senha</span>
        <input
          ref={campoSenha}
          name="senha"
          type="password"
          autoComplete="current-password"
          required
          value={senha}
          onChange={(e) => setSenha(e.target.value)}
          disabled={enviando}
          aria-invalid={recusado || undefined}
        />
      </label>
      {erro && (
        <p role="alert" className="erro-campo">
          {erro}
        </p>
      )}
      <button type="submit" className="gerar" disabled={enviando}>
        {enviando ? "Entrando…" : "Entrar"}
      </button>
    </form>
  );
}
