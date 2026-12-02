import path from "node:path";
import { describe, expect, it } from "vitest";
import { carregarModelos } from "@/lib/templates";

const SCHEMAS = path.resolve(__dirname, "../../schemas");

describe("carregarModelos", () => {
  const modelos = carregarModelos(SCHEMAS);
  const porNome = Object.fromEntries(modelos.map((m) => [m.nome, m]));

  it("lê o plano de Unidade de Neópolis", () => {
    const m = porNome["plano-unidade-neopolis"];
    expect(m.id).toBe("plano-unidade-neopolis/v1");
    expect(m.entradas).toEqual(["turma", "etapa"]);
    expect(m.turmas).toEqual(["6º ano", "7º ano"]);
    expect(m.etapas).toEqual(["1º bimestre", "2º bimestre", "3º bimestre", "4º bimestre"]);
    expect(m.campos).toHaveLength(6);
    expect(m.campos[0]).toEqual({ campo: "especificacoes", rotulo: "Especificações" });
    expect(m.rotuloTexto).toBe("Como pensei o bimestre");
    expect(m.rotuloHabilidades).toBe("Habilidades");
    expect(m.limites).toBeUndefined(); // 230 é alvo, não limite de corte
  });

  it("lê o plano semanal de Penedo", () => {
    const m = porNome["plano-semanal-penedo"];
    expect(m.entradas).toEqual(["turma", "periodo"]);
    expect(m.etapas).toBeUndefined();
    expect(m.campos.map((c) => c.campo)).toEqual(["desdobramentos", "resultado_avaliacao"]);
    expect(m.rotuloTexto).toBe("Como pensei a semana");
    expect(m.limites).toEqual({ desdobramentos: 60, resultado_avaliacao: 90 });
  });

  it("ignora schemas sem x-template", () => {
    expect(modelos.every((m) => m.id)).toBe(true);
  });
});
