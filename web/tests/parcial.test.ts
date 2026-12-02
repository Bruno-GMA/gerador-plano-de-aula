import path from "node:path";
import { describe, expect, it } from "vitest";
import { extrairParcial, parseParcial } from "@/lib/parcial";
import { carregarModelos } from "@/lib/templates";

describe("parseParcial", () => {
  it("fecha array e string abertos", () => {
    expect(parseParcial('{"habilidades": ["EF06LP01", "EF0')).toEqual({ habilidades: ["EF06LP01", "EF0"] });
  });
  it("mantém escapes de aspas e quebra de linha", () => {
    expect(parseParcial('{"a": "linha\\nnova \\"x')).toEqual({ a: 'linha\nnova "x' });
  });
  it("descarta chave incompleta", () => {
    expect(parseParcial('{"a": "x", "b')).toEqual({ a: "x" });
  });
  it("descarta chave sem valor", () => {
    expect(parseParcial('{"a": "x", "b": ')).toEqual({ a: "x" });
    expect(parseParcial('{"a": "x", "b":')).toEqual({ a: "x" });
  });
  it("descarta escape cortado no fim", () => {
    expect(parseParcial('{"a": "x\\')).toEqual({ a: "x" });
    expect(parseParcial('{"a": "x\\u00')).toEqual({ a: "x" });
  });
  it("descarta número ou literal pela metade e vírgula pendente", () => {
    expect(parseParcial('{"a": "x", "n": tr')).toEqual({ a: "x" });
    expect(parseParcial('{"a": ["x",')).toEqual({ a: ["x"] });
  });
  it("lê o JSON completo", () => {
    expect(parseParcial('{"a": ["x"], "b": "y"}')).toEqual({ a: ["x"], b: "y" });
  });
  it("devolve null para vazio", () => {
    expect(parseParcial("")).toBeNull();
    expect(parseParcial("   ")).toBeNull();
  });
});

describe("extrairParcial", () => {
  const modelo = carregarModelos(path.resolve(__dirname, "../../schemas")).find(
    (m) => m.nome === "plano-semanal-penedo",
  )!;
  it("pega habilidades e campos do modelo e ignora o resto", () => {
    const r = extrairParcial(
      { habilidades: ["EF06LP01", 3], desdobramentos: "Leitura", intruso: "x", resultado_avaliacao: 5 },
      modelo,
    );
    expect(r).toEqual({ habilidades: ["EF06LP01"], campos: { desdobramentos: "Leitura" } });
  });
  it("aceita null", () => {
    expect(extrairParcial(null, modelo)).toEqual({ habilidades: [], campos: {} });
  });
});
