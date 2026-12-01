"""llama-server falso para testes: GET /props e POST /v1/chat/completions em SSE, numa thread."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # silencioso nos testes
        pass

    def _json(self, status: int, obj) -> None:
        corpo = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        dono = self.server.dono
        if self.path == "/props":
            self._json(200, dono.props)
        elif self.path == "/health":
            self._json(200, {"status": "ok"})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        dono = self.server.dono
        tamanho = int(self.headers.get("Content-Length", "0"))
        dono.requisicoes.append(json.loads(self.rfile.read(tamanho) or b"{}"))
        if dono.ao_receber is not None:
            dono.ao_receber()
        if dono.status_http != 200:
            self._json(dono.status_http, {"error": {"message": "falha simulada"}})
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for trecho in dono.trechos:
            campo, valor = trecho if isinstance(trecho, tuple) else ("data", trecho)
            self.wfile.write(f"{campo}: {valor}\n\n".encode())
            self.wfile.flush()


class ServidorFalso:
    def __init__(self, trechos=None, props=None, status_http=200, ao_receber=None):
        self.trechos = list(trechos or [])
        self.props = props or {}
        self.status_http = status_http
        self.ao_receber = ao_receber
        self.requisicoes: list[dict] = []
        self._srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._srv.dono = self
        self.url = f"http://127.0.0.1:{self._srv.server_address[1]}"
        self._thread = threading.Thread(target=self._srv.serve_forever, daemon=True)

    def __enter__(self) -> "ServidorFalso":
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._srv.shutdown()
        self._srv.server_close()
        self._thread.join()


def trechos_de_conteudo(conteudo: str, timings: dict | None = None, usage: dict | None = None, partes: int = 3):
    """Divide `conteudo` em `partes` deltas e termina com um trecho final (timings/usage) e [DONE]."""
    passo = max(1, len(conteudo) // partes)
    trechos = [json.dumps({"choices": [{"delta": {"role": "assistant"}}]})]
    for i in range(0, len(conteudo), passo):
        trechos.append(json.dumps({"choices": [{"delta": {"content": conteudo[i : i + passo]}}]}))
    final = {"choices": [{"delta": {}, "finish_reason": "stop"}]}
    if timings is not None:
        final["timings"] = timings
    if usage is not None:
        final["usage"] = usage
    trechos.append(json.dumps(final))
    trechos.append("[DONE]")
    return trechos
