"use client";

import { Check, Copy } from "lucide-react";
import { useEffect, useState } from "react";

type Props = {
  texto: string;
  rotulo: string;
  ativo: boolean;
  copiado: boolean;
  onCopiado: () => void;
};

/** Copia só o texto (sem rótulo). O ícone vira um visto por ~2 s; o segmento guarda o estado "copiado". */
export function BotaoCopiar({ texto, rotulo, ativo, copiado, onCopiado }: Props) {
  const [agora, setAgora] = useState(false);
  const [falhou, setFalhou] = useState(false);

  useEffect(() => {
    if (!agora) return;
    const t = setTimeout(() => setAgora(false), 2000);
    return () => clearTimeout(t);
  }, [agora]);

  async function copiar() {
    try {
      await navigator.clipboard.writeText(texto);
      setFalhou(false);
      setAgora(true);
      onCopiado();
    } catch {
      setFalhou(true);
    }
  }

  return (
    <button
      type="button"
      className="copiar"
      data-copiado={copiado || undefined}
      disabled={!ativo}
      onClick={copiar}
      aria-label={falhou ? `Não deu para copiar ${rotulo}. Selecione o texto e copie.` : `Copiar ${rotulo}`}
      title={ativo ? `Copiar ${rotulo}` : "Disponível quando o plano terminar"}
    >
      {agora ? <Check aria-hidden size={18} strokeWidth={2.5} /> : <Copy aria-hidden size={18} strokeWidth={2} />}
      <span>{falhou ? "Copie à mão" : agora ? "Copiado" : copiado ? "Copiar de novo" : "Copiar"}</span>
    </button>
  );
}
