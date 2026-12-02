import { config, schemasDir } from "./config";
import { carregarModelos, type ModeloPlano } from "./templates";

let cache: ModeloPlano[] | undefined;

/** Os modelos não mudam com o processo de pé (vêm da imagem). */
export function modelos(): ModeloPlano[] {
  cache ??= carregarModelos(schemasDir(config()));
  return cache;
}
