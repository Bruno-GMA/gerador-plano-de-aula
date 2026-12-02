"""llama-server falso para desenvolver a tela sem o modelo: responde /props e /v1/chat/completions em SSE, devagar.

O plano segue o JSON Schema do próprio pedido (códigos = os 2 primeiros do enum; textos de exemplo cortados no
maxLength), então serve para os dois modelos de plano. NÃO é dado de pesquisa: rode com um banco de logs de teste.

    python3 scripts/llama_falso.py --porta 8089 --atraso 0.05
"""
import argparse
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

EXEMPLOS = [
    "Leitura e comparação de notícias sobre um mesmo fato em jornais impressos e sites, observando título, lide e "
    "fontes citadas por cada veículo.",
    "Leitura compartilhada em duplas, quadro comparativo coletivo e conversa orientada sobre as escolhas de cada "
    "veículo: o que entra, o que fica de fora e por quê.",
    "Produção de uma notícia curta sobre um fato da escola, com revisão em pares; avaliação por rubrica com foco em "
    "lide, fontes e linguagem impessoal.",
    "Jornais impressos, notícias projetadas, quadro e fichas de comparação.",
    "BNCC (2018); livro didático adotado pela rede; jornais locais da semana.",
    "Textos mais curtos e quadro comparativo já iniciado para quem precisar de apoio na leitura.",
]


def plano(schema: dict) -> dict:
    saida = {}
    i = 0
    for nome, prop in schema["properties"].items():
        if prop.get("type") == "array":
            saida[nome] = prop["items"]["enum"][:2]
        else:
            texto = EXEMPLOS[i % len(EXEMPLOS)]
            i += 1
            saida[nome] = texto[: prop.get("maxLength", len(texto))].rstrip()
    return saida


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _json(self, obj) -> None:
        corpo = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        self._json({"model_path": "/dev/falso-Q4_0.gguf", "default_generation_settings": {"n_ctx": 4096},
                    "build_info": "falso"})

    def do_POST(self):
        pedido = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")
        schema = pedido["response_format"]["json_schema"]["schema"]
        conteudo = json.dumps(plano(schema), ensure_ascii=False)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        time.sleep(self.server.atraso * 40)  # "processamento do prompt"
        for i in range(0, len(conteudo), 6):
            evento = {"choices": [{"delta": {"content": conteudo[i : i + 6]}}]}
            self.wfile.write(f"data: {json.dumps(evento)}\n\n".encode())
            self.wfile.flush()
            time.sleep(self.server.atraso)
        fim = {"choices": [{"delta": {}, "finish_reason": "stop"}]}
        self.wfile.write(f"data: {json.dumps(fim)}\n\ndata: [DONE]\n\n".encode())


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--porta", type=int, default=8089)
    p.add_argument("--atraso", type=float, default=0.05, help="segundos entre trechos")
    args = p.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", args.porta), Handler)
    srv.atraso = args.atraso
    print(f"llama falso em http://127.0.0.1:{args.porta}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
