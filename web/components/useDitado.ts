"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { Ditado, avisoServico, criarReconhecimento, temVoz } from "@/lib/voz";

const nada = () => () => {};

/** Liga a lib/voz.ts à tela. `disponivel` é false no servidor e nos navegadores sem a API (o botão não aparece). */
export function useDitado(texto: string, max: number, aoTexto: (t: string) => void) {
  const disponivel = useSyncExternalStore(nada, () => temVoz(window as never), () => false);
  const aviso = useSyncExternalStore(nada, () => avisoServico(navigator.userAgent), () => "");
  const [gravando, setGravando] = useState(false);
  const [parcial, setParcial] = useState("");
  const [erro, setErro] = useState("");
  // o reconhecedor responde fora do ciclo do React: sempre o texto e o callback mais recentes
  const atual = useRef({ texto, aoTexto });
  useEffect(() => {
    atual.current = { texto, aoTexto };
  });
  const ditado = useRef<Ditado | null>(null);

  useEffect(() => () => ditado.current?.parar(), []);

  function iniciar() {
    ditado.current ??= new Ditado(() => criarReconhecimento(window as never), {
      texto: () => atual.current.texto,
      max,
      aoTexto: (t) => {
        atual.current.texto = t; // duas frases no mesmo evento: a segunda vê a primeira
        atual.current.aoTexto(t);
      },
      aoParcial: setParcial,
      aoErro: setErro,
      aoGravando: setGravando,
    });
    ditado.current.iniciar();
  }

  return { disponivel, aviso, gravando, parcial, erro, iniciar, parar: () => ditado.current?.parar() };
}
