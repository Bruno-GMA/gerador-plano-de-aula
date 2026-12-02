import path from "node:path";
import { describe, expect, it } from "vitest";
import { ESTADO_INICIAL, MSG_ERRO, MSG_SEM_CANDIDATAS, reduzir, type EstadoGeracao } from "@/lib/estado";
import { carregarModelos } from "@/lib/templates";

const modelo = carregarModelos(path.resolve(__dirname, "../../schemas")).find((m) => m.nome === "plano-semanal-penedo")!;
const PLANO = {
  template_id: "plano-semanal-penedo/v1",
  cabecalho: { Turma: "6º ano", "Período": "30/11 a 04/12" },
  habilidades: [{ codigo: "EF67LP03", descricao_oficial: "Comparar informações." }],
  campos: [
    { campo: "desdobramentos", rotulo: "Desdobramentos", texto: "Leitura de notícias." },
    { campo: "resultado_avaliacao", rotulo: "Resultado", texto: "Notícia escrita." },
  ],
};

const iniciado = (): EstadoGeracao => reduzir(ESTADO_INICIAL, { tipo: "iniciar", modelo });
const aplicar = (e: EstadoGeracao, ...acoes: Parameters<typeof reduzir>[1][]) => acoes.reduce(reduzir, e);

describe("reduzir", () => {
  it("iniciar vai para recuperando e limpa a geração anterior", () => {
    const e = iniciado();
    expect(e.fase).toBe("recuperando");
    expect(e.bruto).toBe("");
    expect(e.plano).toBeUndefined();
  });

  it("candidatas guarda as descrições oficiais", () => {
    const e = aplicar(iniciado(), {
      tipo: "candidatas",
      habilidades: [{ codigo: "EF67LP03", descricao_oficial: "Comparar informações." }],
    });
    expect(e.fase).toBe("recuperando");
    expect(e.descricoes).toEqual({ EF67LP03: "Comparar informações." });
  });

  it("trechos juntam o texto, viram parcial e marcam o campo ativo", () => {
    const e = aplicar(
      iniciado(),
      { tipo: "trecho", texto: '{"habilidades": ["EF67LP03"], "desdo' },
      { tipo: "trecho", texto: 'bramentos": "Leitura de' },
    );
    expect(e.fase).toBe("escrevendo");
    expect(e.parcial).toEqual({ habilidades: ["EF67LP03"], campos: { desdobramentos: "Leitura de" } });
    expect(e.campoAtivo).toBe("desdobramentos");
  });

  it("fim ok troca o parcial pelo plano final", () => {
    const e = aplicar(iniciado(), { tipo: "trecho", texto: '{"habilidades": [' }, {
      tipo: "fim", status: "ok", log_id: 12, plano: PLANO, erro: "",
    });
    expect(e.fase).toBe("pronta");
    expect(e.plano).toEqual(PLANO);
    expect(e.logId).toBe(12);
    expect(e.campoAtivo).toBeUndefined();
  });

  it("fim sem_candidatas pede mais detalhes", () => {
    const e = aplicar(iniciado(), { tipo: "fim", status: "sem_candidatas", log_id: 3, plano: null, erro: "x" });
    expect(e.fase).toBe("falhou");
    expect(e.erro).toBe(MSG_SEM_CANDIDATAS);
    expect(MSG_SEM_CANDIDATAS).toBe("Descreva um pouco mais a aula: gênero textual, atividades.");
  });

  it.each(["erro_servidor", "saida_invalida", "entrada_invalida"])("fim %s mostra a mensagem genérica", (status) => {
    const e = aplicar(iniciado(), { tipo: "fim", status, log_id: null, plano: null, erro: "detalhe técnico" });
    expect(e.fase).toBe("falhou");
    expect(e.erro).toBe(MSG_ERRO);
    expect(MSG_ERRO).toBe("Não foi possível gerar o plano. Tente de novo.");
  });

  it("falha avulsa (rede, 409) leva a mensagem dada", () => {
    const e = aplicar(iniciado(), { tipo: "falha", erro: "Já existe um plano sendo gerado. Aguarde terminar." });
    expect(e.fase).toBe("falhou");
    expect(e.erro).toBe("Já existe um plano sendo gerado. Aguarde terminar.");
  });

  it("copiar marca o campo, só quando pronta", () => {
    const pronto = aplicar(iniciado(), { tipo: "fim", status: "ok", log_id: 1, plano: PLANO, erro: "" });
    expect(aplicar(pronto, { tipo: "copiado", chave: "desdobramentos" }).copiados).toEqual(["desdobramentos"]);
    expect(aplicar(iniciado(), { tipo: "copiado", chave: "desdobramentos" }).copiados).toEqual([]);
  });
});
