import { describe, expect, it } from "vitest";
import { Ditado, MSG_VOZ, acrescentar, avisoServico, temVoz, type Reconhecimento } from "@/lib/voz";

/** SpeechRecognition falso: o teste dispara os eventos. */
class Falso implements Reconhecimento {
  lang = "";
  continuous = false;
  interimResults = false;
  onresult: Reconhecimento["onresult"] = null;
  onerror: Reconhecimento["onerror"] = null;
  onend: Reconhecimento["onend"] = null;
  inicios = 0;
  paradas = 0;
  start() {
    this.inicios++;
  }
  stop() {
    this.paradas++;
    this.onend?.();
  }
  resultado(resultIndex: number, itens: [string, boolean][]) {
    const results = itens.map(([t, isFinal]) => Object.assign([{ transcript: t }], { isFinal }));
    this.onresult?.({ resultIndex, results });
  }
  erro(error: string) {
    this.onerror?.({ error });
    this.onend?.();
  }
}

function montar(max = 4000) {
  const r = new Falso();
  const ev = { finais: [] as string[], parciais: [] as string[], erros: [] as string[], gravando: [] as boolean[] };
  let texto = "";
  const d = new Ditado(() => r, {
    texto: () => texto,
    max,
    aoTexto: (t) => {
      texto = t;
      ev.finais.push(t);
    },
    aoParcial: (p) => ev.parciais.push(p),
    aoErro: (m) => ev.erros.push(m),
    aoGravando: (g) => ev.gravando.push(g),
  });
  return { r, d, ev, texto: () => texto, setTexto: (t: string) => (texto = t) };
}

describe("acrescentar", () => {
  it("junta com um espaço e respeita o limite", () => {
    expect(acrescentar("", " leitura de notícia ", 4000)).toEqual({ texto: "leitura de notícia", cheio: false });
    expect(acrescentar("Semana de notícia.  ", "depois charge", 4000).texto).toBe("Semana de notícia. depois charge");
    expect(acrescentar("abc", "defgh", 7)).toEqual({ texto: "abc def", cheio: true });
    expect(acrescentar("abc", "", 7)).toEqual({ texto: "abc", cheio: false });
  });
});

describe("Ditado", () => {
  it("configura pt-BR contínuo com resultados parciais", () => {
    const { r, d, ev } = montar();
    d.iniciar();
    expect([r.lang, r.continuous, r.interimResults, r.inicios]).toEqual(["pt-BR", true, true, 1]);
    expect(ev.gravando).toEqual([true]);
  });

  it("acrescenta o final ao texto e mostra o parcial até virar final", () => {
    const { r, d, ev, setTexto, texto } = montar();
    setTexto("Já escrevi isto.");
    d.iniciar();
    r.resultado(0, [["vamos ler", false]]);
    expect(ev.parciais.at(-1)).toBe("vamos ler");
    r.resultado(0, [["vamos ler notícias", true], ["e depois", false]]);
    expect(texto()).toBe("Já escrevi isto. vamos ler notícias");
    expect(ev.parciais.at(-1)).toBe("e depois");
    r.resultado(1, [["vamos ler notícias", true], ["e depois charges", true]]);
    expect(texto()).toBe("Já escrevi isto. vamos ler notícias e depois charges");
    expect(ev.parciais.at(-1)).toBe("");
  });

  it("reinicia sozinho no fim da sessão enquanto não clicar em Parar", () => {
    const { r, d, ev } = montar();
    d.iniciar();
    r.onend?.();
    r.onend?.();
    expect(r.inicios).toBe(3);
    d.parar();
    expect(r.inicios).toBe(3);
    expect(ev.gravando.at(-1)).toBe(false);
  });

  it("para ao atingir o limite de caracteres", () => {
    const { r, d, ev, texto } = montar(10);
    d.iniciar();
    r.resultado(0, [["uma frase bem longa", true]]);
    expect(texto()).toBe("uma frase");
    expect(r.paradas).toBe(1);
    expect(ev.gravando.at(-1)).toBe(false);
    expect(r.inicios).toBe(1);
  });

  it("no-speech segue gravando", () => {
    const { r, d, ev } = montar();
    d.iniciar();
    r.erro("no-speech");
    expect(ev.erros.filter(Boolean)).toEqual([]);
    expect(r.inicios).toBe(2);
    expect(ev.gravando.at(-1)).toBe(true);
  });

  it.each([
    ["not-allowed", MSG_VOZ.permissao],
    ["service-not-allowed", MSG_VOZ.permissao],
    ["network", MSG_VOZ.rede],
    ["audio-capture", MSG_VOZ.microfone],
    ["qualquer-outro", MSG_VOZ.outro],
  ])("o erro %s para a gravação com a mensagem certa", (codigo, msg) => {
    const { r, d, ev } = montar();
    d.iniciar();
    r.erro(codigo);
    expect(ev.erros.filter(Boolean)).toEqual([msg]);
    expect(r.inicios).toBe(1);
    expect(ev.gravando.at(-1)).toBe(false);
  });

  it("aborted (parada pelo próprio app) não mostra erro", () => {
    const { r, d, ev } = montar();
    d.iniciar();
    d.parar();
    r.erro("aborted");
    expect(ev.erros.filter(Boolean)).toEqual([]);
  });

  it("start que lança vira erro, sem ficar gravando", () => {
    const { r, d, ev } = montar();
    r.start = () => {
      throw new Error("InvalidStateError");
    };
    d.iniciar();
    expect(ev.erros.filter(Boolean)).toEqual([MSG_VOZ.outro]);
    expect(ev.gravando.at(-1)).toBe(false);
  });

  it("um novo iniciar limpa o erro anterior", () => {
    const { r, d, ev } = montar();
    d.iniciar();
    r.erro("network");
    d.iniciar();
    expect(ev.erros.at(-1)).toBe("");
    expect(ev.gravando.at(-1)).toBe(true);
  });
});

describe("temVoz e avisoServico", () => {
  const Rec = function () {};
  it("exige a API e contexto seguro", () => {
    expect(temVoz({ isSecureContext: true, SpeechRecognition: Rec })).toBe(true);
    expect(temVoz({ isSecureContext: true, webkitSpeechRecognition: Rec })).toBe(true);
    expect(temVoz({ isSecureContext: false, webkitSpeechRecognition: Rec })).toBe(false);
    expect(temVoz({ isSecureContext: true })).toBe(false);
  });

  it("nomeia o serviço conforme o navegador", () => {
    expect(avisoServico("Mozilla/5.0 ... Chrome/131.0 Safari/537.36 Edg/131.0")).toBe("O áudio é transcrito pela Microsoft.");
    expect(avisoServico("Mozilla/5.0 ... Chrome/131.0 Safari/537.36")).toBe("O áudio é transcrito pelo Google.");
  });
});
