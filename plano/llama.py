"""Cliente do llama-server: chat em streaming (com tempo até o primeiro token) e GET /props.

Só biblioteca padrão. Nada é estimado: o que o servidor não informar fica `None` em `metricas`.
"""
import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass


class ErroServidor(RuntimeError):
    """Falha de conexão, HTTP diferente de 200, evento de erro ou trecho ilegível vindo do llama-server."""


@dataclass
class Resposta:
    content: str
    ttft_ms: float | None
    total_ms: float
    usage: dict | None
    timings: dict | None


def _ms(desde: float) -> float:
    return round((time.monotonic() - desde) * 1000, 1)


def _mensagem_de_erro(dado: str) -> str:
    try:
        obj = json.loads(dado)
    except json.JSONDecodeError:
        return dado[:200]
    if isinstance(obj, dict):
        interno = obj.get("error", obj)
        if isinstance(interno, dict):
            return str(interno.get("message", interno))
        return str(interno)
    return str(obj)


def chat_stream(url: str, body: dict, timeout: float = 600,
                ao_trecho: Callable[[str], None] | None = None) -> Resposta:
    """`ao_trecho(texto)` recebe cada pedaço de conteúdo assim que chega (para a tela pintar o plano)."""
    corpo = dict(body, stream=True)
    req = urllib.request.Request(
        url.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(corpo).encode(),
        headers={"Content-Type": "application/json", "Accept": "text/event-stream"},
    )
    partes: list[str] = []
    ttft_ms = None
    usage = timings = None
    terminou = False  # [DONE] ou finish_reason; sem isso, EOF = servidor caiu no meio
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            while True:
                linha = resp.readline()
                if not linha:
                    break
                linha = linha.decode("utf-8", errors="replace").strip()
                if linha.startswith("error:"):
                    raise ErroServidor(_mensagem_de_erro(linha[len("error:") :].strip()))
                if not linha.startswith("data:"):
                    continue
                dado = linha[len("data:") :].strip()
                if dado == "[DONE]":
                    terminou = True
                    break
                try:
                    evento = json.loads(dado)
                except json.JSONDecodeError as e:
                    raise ErroServidor(f"trecho ilegível no stream: {dado[:80]!r}") from e
                if evento.get("error"):
                    erro = evento["error"]
                    raise ErroServidor(erro.get("message", str(erro)) if isinstance(erro, dict) else str(erro))
                for escolha in evento.get("choices") or []:
                    if escolha.get("finish_reason"):
                        terminou = True
                    texto = (escolha.get("delta") or {}).get("content")
                    if isinstance(texto, str) and texto:
                        if ttft_ms is None:
                            ttft_ms = _ms(t0)
                        partes.append(texto)
                        if ao_trecho is not None:
                            ao_trecho(texto)
                if evento.get("usage"):
                    usage = evento["usage"]
                if evento.get("timings"):
                    timings = evento["timings"]
    except urllib.error.HTTPError as e:
        raise ErroServidor(f"llama-server respondeu HTTP {e.code}") from e
    except (urllib.error.URLError, OSError) as e:
        raise ErroServidor(f"llama-server inacessível em {url}: {e}") from e
    if not terminou:
        raise ErroServidor("stream interrompido antes do fim (sem [DONE] nem finish_reason)")
    return Resposta("".join(partes), ttft_ms, _ms(t0), usage, timings)


def props(url: str, timeout: float = 10) -> dict:
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/props", timeout=timeout) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        raise ErroServidor(f"/props respondeu HTTP {e.code}") from e
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as e:
        raise ErroServidor(f"/props inacessível em {url}: {e}") from e


def metricas(resposta: Resposta) -> dict:
    usage = resposta.usage or {}
    timings = resposta.timings or {}
    prompt_tokens = usage.get("prompt_tokens")
    if prompt_tokens is None and "prompt_n" in timings:
        prompt_tokens = timings["prompt_n"] + timings.get("cache_n", 0)
    gen_tokens = usage.get("completion_tokens")
    if gen_tokens is None:
        gen_tokens = timings.get("predicted_n")
    return {
        "prompt_tokens": prompt_tokens,
        "gen_tokens": gen_tokens,
        "tokens_per_s": timings.get("predicted_per_second"),
        "ttft_ms": resposta.ttft_ms,
        "total_ms": resposta.total_ms,
    }
