import fs from "node:fs";
import path from "node:path";

export type Entrada = "turma" | "etapa" | "periodo";

/** Um modelo de plano, lido do `x-template` de `schemas/<nome>.schema.json` (fonte única, a mesma do pipeline). */
export type ModeloPlano = {
  nome: string;
  id: string;
  tipo: string;
  turmas: string[];
  etapas?: string[];
  entradas: Entrada[];
  rotuloTexto: string;
  rotuloHabilidades: string;
  /** Campos de texto na ordem do schema, sem `habilidades`. */
  campos: { campo: string; rotulo: string }[];
};

type Schema = {
  properties: Record<string, { type?: string }>;
  "x-template"?: {
    id: string;
    tipo: string;
    turmas: string[];
    etapas?: string[];
    entradas: Entrada[];
    prompt_texto_livre: string;
    rotulos: Record<string, string>;
  };
};

export function carregarModelos(dir: string): ModeloPlano[] {
  return fs
    .readdirSync(dir)
    .filter((f) => f.endsWith(".schema.json"))
    .sort()
    .flatMap((arquivo) => {
      const schema = JSON.parse(fs.readFileSync(path.join(dir, arquivo), "utf-8")) as Schema;
      const meta = schema["x-template"];
      if (!meta) return [];
      const modelo: ModeloPlano = {
        nome: arquivo.replace(/\.schema\.json$/, ""),
        id: meta.id,
        tipo: meta.tipo,
        turmas: meta.turmas,
        entradas: meta.entradas,
        rotuloTexto: meta.prompt_texto_livre,
        rotuloHabilidades: meta.rotulos.habilidades,
        campos: Object.entries(schema.properties)
          .filter(([, p]) => p.type === "string")
          .map(([campo]) => ({ campo, rotulo: meta.rotulos[campo] })),
      };
      if (meta.entradas.includes("etapa")) modelo.etapas = meta.etapas;
      return [modelo];
    });
}
