import path from "node:path";
import { describe, expect, it } from "vitest";
import { carregarModelos } from "@/lib/templates";
import { validarAvaliacao, validarGeracao } from "@/lib/validar";

const modelos = carregarModelos(path.resolve(__dirname, "../../schemas"));
const unidade = { template: "plano-unidade-neopolis", turma: "6º ano", etapa: "2º bimestre", texto: "Leitura." };
const semanal = { template: "plano-semanal-penedo", turma: "7º ano", periodo: "30/11 a 04/12", texto: "Leitura." };

describe("validarGeracao", () => {
  it("aceita entradas válidas dos dois modelos", () => {
    expect(validarGeracao(unidade, modelos)).toEqual({ ok: true, entrada: unidade });
    expect(validarGeracao(semanal, modelos)).toEqual({ ok: true, entrada: semanal });
  });
  it.each([
    ["modelo desconhecido", { ...unidade, template: "outro" }],
    ["turma fora da lista", { ...unidade, turma: "8º ano" }],
    ["etapa fora da lista", { ...unidade, etapa: "5º bimestre" }],
    ["período ausente no semanal", { ...semanal, periodo: undefined }],
    ["período só com espaços", { ...semanal, periodo: "  " }],
    ["texto só com espaços", { ...unidade, texto: "   " }],
    ["texto longo demais", { ...unidade, texto: "a".repeat(4001) }],
    ["corpo que não é objeto", null],
    ["período com caractere de controle", { ...semanal, periodo: "30/11\u0000" }],
    ["período longo demais", { ...semanal, periodo: "a".repeat(61) }],
  ])("rejeita %s", (_nome, corpo) => {
    expect(validarGeracao(corpo, modelos).ok).toBe(false);
  });
  it("não repassa campo que o modelo não usa", () => {
    const r = validarGeracao({ ...semanal, etapa: "1º bimestre" }, modelos);
    expect(r).toEqual({ ok: true, entrada: semanal });
  });
});

describe("validarAvaliacao", () => {
  it("aceita avaliação completa", () => {
    expect(validarAvaliacao({ log_id: 3, usable: false, difficulty: 4, comment: "x" })).toEqual({
      ok: true,
      avaliacao: { log_id: 3, usable: false, difficulty: 4, comment: "x" },
    });
  });
  it.each([
    ["dificuldade 0", { log_id: 3, usable: true, difficulty: 0 }],
    ["dificuldade 6", { log_id: 3, usable: true, difficulty: 6 }],
    ["dificuldade fracionária", { log_id: 3, usable: true, difficulty: 2.5 }],
    ["usable ausente", { log_id: 3, difficulty: 2 }],
    ["log_id string", { log_id: "1", usable: true, difficulty: 2 }],
    ["comentário longo", { log_id: 3, usable: true, difficulty: 2, comment: "a".repeat(1001) }],
    ["comentário com caractere nulo", { log_id: 3, usable: true, difficulty: 2, comment: "ok\u0000" }],
  ])("rejeita %s", (_nome, corpo) => {
    expect(validarAvaliacao(corpo).ok).toBe(false);
  });
});
