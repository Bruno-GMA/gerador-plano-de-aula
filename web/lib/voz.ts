/**
 * Entrada por voz no texto livre (spec 2026-12-02-melhorias-futuras-design.md §3): Web Speech API do navegador, pt-BR.
 * Só a tela: nada vai para o Python nem para o log. O reconhecedor é injetável para os testes.
 */

/** O pedaço da SpeechRecognition que usamos (Chrome/Edge expõem como webkitSpeechRecognition). */
export interface Reconhecimento {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((ev: { resultIndex: number; results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null;
  onerror: ((ev: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
}

export const MSG_VOZ = {
  permissao: "Permita o uso do microfone no navegador para falar.",
  rede: "Sem conexão para reconhecer a voz. Digite ou tente de novo.",
  microfone: "Nenhum microfone encontrado. Confira se ele está ligado.",
  outro: "Não foi possível reconhecer a voz. Digite ou tente de novo.",
};

function mensagem(codigo: string): string | null {
  if (codigo === "no-speech" || codigo === "aborted") return null; // silêncio segue gravando; aborted é a nossa parada
  if (codigo === "not-allowed" || codigo === "service-not-allowed") return MSG_VOZ.permissao;
  if (codigo === "network") return MSG_VOZ.rede;
  if (codigo === "audio-capture") return MSG_VOZ.microfone;
  return MSG_VOZ.outro;
}

/** Junta a frase ao fim do texto, com um espaço, sem passar de `max`. `cheio` = chegou ao limite. */
export function acrescentar(texto: string, frase: string, max: number): { texto: string; cheio: boolean } {
  const f = frase.trim();
  if (!f) return { texto, cheio: false };
  const base = texto.trimEnd();
  const junto = base ? `${base} ${f}` : f;
  if (junto.length < max) return { texto: junto, cheio: false };
  return { texto: junto.slice(0, max).trimEnd(), cheio: true };
}

type Opcoes = {
  /** O texto atual da caixa (lido na hora: ela pode digitar enquanto fala). */
  texto: () => string;
  max: number;
  aoTexto: (texto: string) => void;
  aoParcial: (parcial: string) => void;
  /** Mensagem para a professora; "" limpa. */
  aoErro: (mensagem: string) => void;
  aoGravando: (gravando: boolean) => void;
};

export class Ditado {
  private r: Reconhecimento | null = null;
  /** Ela clicou em Parar (ou o limite/erro parou): o `onend` não reinicia. */
  private parado = true;
  private cheio = false;

  constructor(
    private readonly criar: () => Reconhecimento,
    private readonly o: Opcoes,
  ) {}

  iniciar(): void {
    if (this.r && !this.parado) return;
    this.parado = false;
    this.cheio = false;
    this.o.aoErro("");
    const r = this.criar();
    this.r = r;
    r.lang = "pt-BR";
    r.continuous = true;
    r.interimResults = true;
    r.onresult = (ev) => {
      if (this.cheio) return;
      let parcial = "";
      for (let i = ev.resultIndex; i < ev.results.length; i++) {
        const res = ev.results[i];
        if (!res.isFinal) {
          parcial += res[0].transcript;
          continue;
        }
        const r2 = acrescentar(this.o.texto(), res[0].transcript, this.o.max);
        this.o.aoTexto(r2.texto);
        if (r2.cheio) {
          this.cheio = true;
          this.o.aoParcial("");
          this.parar();
          return;
        }
      }
      this.o.aoParcial(parcial.trim());
    };
    r.onerror = (ev) => {
      const msg = mensagem(ev.error);
      if (msg === null) return;
      this.parado = true;
      this.o.aoErro(msg);
    };
    r.onend = () => {
      if (this.r !== r) return; // sessão antiga
      if (!this.parado) {
        this.comecar(r); // o Chrome encerra depois de um silêncio: continua até ela clicar em Parar
        return;
      }
      this.o.aoParcial("");
      this.o.aoGravando(false);
    };
    this.o.aoGravando(true);
    this.comecar(r);
  }

  parar(): void {
    this.parado = true;
    try {
      this.r?.stop(); // o onend avisa que parou
    } catch {
      this.o.aoGravando(false);
    }
  }

  private comecar(r: Reconhecimento): void {
    try {
      r.start();
    } catch {
      this.parado = true;
      this.o.aoErro(MSG_VOZ.outro);
      this.o.aoParcial("");
      this.o.aoGravando(false);
    }
  }
}

type JanelaVoz = { isSecureContext?: boolean; SpeechRecognition?: unknown; webkitSpeechRecognition?: unknown };

/** O botão só existe com a API e em contexto seguro (HTTPS ou localhost). */
export function temVoz(w: JanelaVoz): boolean {
  return Boolean(w.isSecureContext && (w.SpeechRecognition || w.webkitSpeechRecognition));
}

export function criarReconhecimento(w: JanelaVoz): Reconhecimento {
  const Classe = (w.SpeechRecognition ?? w.webkitSpeechRecognition) as new () => Reconhecimento;
  return new Classe();
}

/** No Edge o áudio vai para a Microsoft; nos demais navegadores com a API (Chrome & cia.), para o Google. */
export function avisoServico(userAgent: string): string {
  return /\bEdg\//.test(userAgent) ? "O áudio é transcrito pela Microsoft." : "O áudio é transcrito pelo Google.";
}
