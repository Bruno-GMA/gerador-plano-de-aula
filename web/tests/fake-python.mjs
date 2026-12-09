// Finge `python -m plano.gerar` e `python -m plano.logs` para os testes das rotas.
// Comportamento de plano.gerar pelo --template: ok | lento | morre | falha.
import fs from "node:fs";

const argv = process.argv.slice(2);
const valor = (flag) => {
  const igual = argv.find((a) => a.startsWith(`${flag}=`));
  if (igual) return igual.slice(flag.length + 1);
  const i = argv.indexOf(flag);
  return i >= 0 ? argv[i + 1] : undefined;
};
if (process.env.FAKE_ARGV_OUT) fs.writeFileSync(process.env.FAKE_ARGV_OUT, JSON.stringify(argv));
const emitir = (o) => process.stdout.write(JSON.stringify(o) + "\n");

if (argv[1] === "plano.logs") {
  let comentario = "";
  process.stdin.setEncoding("utf-8");
  process.stdin.on("data", (d) => (comentario += d));
  process.stdin.on("end", () => {
    if (process.env.FAKE_STDIN_OUT) fs.writeFileSync(process.env.FAKE_STDIN_OUT, comentario);
    process.exit(valor("--id") === "999" ? 2 : 0);
  });
} else {

let texto = "";
process.stdin.setEncoding("utf-8");
process.stdin.on("data", (d) => (texto += d));
process.stdin.on("end", async () => {
  if (process.env.FAKE_STDIN_OUT) fs.writeFileSync(process.env.FAKE_STDIN_OUT, texto);
  const modo = valor("--template");
  emitir({ tipo: "candidatas", habilidades: [{ codigo: "EF06LP01", descricao_oficial: "Descrição." }] });
  emitir({ tipo: "trecho", texto: '{"habilidades": ["EF06' });
  if (modo === "morre") {
    process.stderr.write("Traceback: falha simulada\n");
    process.exit(3);
  }
  if (modo === "falha") {
    process.stderr.write("erro: banco da BNCC inacessível em /app/data/bncc.sqlite: unable to open database file\n");
    emitir({ tipo: "fim", status: "erro_servidor", log_id: null, plano: null, erro: "banco da BNCC inacessível", avisos: [] });
    process.exit(3);
  }
  if (modo === "lento") await new Promise((r) => setTimeout(r, 400));
  emitir({ tipo: "trecho", texto: 'LP01"]}' });
  emitir({ tipo: "fim", status: "ok", log_id: 7, plano: { habilidades: [] }, erro: "", avisos: [] });
});
}
