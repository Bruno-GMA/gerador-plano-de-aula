"""Teste de fumaça da geração restrita: um plano real no llama-server, conferindo enum, maxItems e maxLength.

Não é benchmark: tempos impressos são só informativos.

    python3 -m plano.smoke --url http://127.0.0.1:8080 \
      --template schemas/plano-unidade-neopolis.schema.json \
      --candidatas plano/exemplos/candidatas-noticia.json --texto "..." [--turma ...] [--etapa ... | --periodo ...]
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from plano.template import (
    ENTRADA_ROTULOS,
    alvo_por_campo,
    aparar_campos,
    clean_codes,
    field_lengths,
    load_template,
    request_schema,
)

TIMEOUT_S = 600


def resolve_entradas(template: dict, valores: dict[str, str | None]) -> dict[str, str]:
    """Só as entradas que o modelo pede (`x-template.entradas`), na ordem dele; falta de uma é erro."""
    saida = {}
    for chave in template["x-template"]["entradas"]:
        if not valores.get(chave):
            raise ValueError(f"falta a entrada: {chave}")
        saida[chave] = valores[chave]
    return saida


def build_messages(template: dict, candidatas: dict[str, str], texto: str, entradas: dict[str, str]) -> list[dict]:
    meta = template["x-template"]
    alvos = alvo_por_campo(template)
    hab = template["properties"]["habilidades"]
    linhas = []
    for campo in template["properties"]:
        rotulo, descricao = meta["rotulos"][campo], meta["descricoes"][campo]
        if campo == "habilidades":
            linhas.append(f"- {rotulo} (escolha de {hab['minItems']} a {hab['maxItems']} da lista): {descricao}")
        else:
            linhas.append(f"- {rotulo} (até {alvos[campo]} caracteres): {descricao}")
    lista = "\n".join(f"{codigo}: {descricao}" for codigo, descricao in candidatas.items())
    system = (
        f"Você ajuda uma professora de {meta['componente']} a montar um {meta['prompt_plano']}. "
        f"Responda só com o JSON pedido.\n"
        f"Campos, nesta ordem:\n" + "\n".join(linhas) + "\n"
        f"Não cite nomes de alunos.\n"
        f"Habilidades candidatas (BNCC):\n{lista}"
    )
    contexto = " ".join(f"{ENTRADA_ROTULOS[chave]}: {entradas[chave]}." for chave in meta["entradas"])
    user = f"{contexto}\n{meta['prompt_texto_livre']}:\n{texto}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def check_output(content: str, template: dict, candidate_codes: list[str]) -> dict:
    try:
        out = json.loads(content)
    except json.JSONDecodeError as e:
        return {"ok": False, "erro": f"JSON inválido: {e}"}
    raw = out.get("habilidades", [])
    lengths = field_lengths(out, template)
    teto = {n: p["maxLength"] for n, p in template["properties"].items() if "maxLength" in p}
    problemas = []
    if not 1 <= len(raw) <= template["properties"]["habilidades"]["maxItems"]:
        problemas.append(f"{len(raw)} habilidades")
    fora = [c for c in raw if c not in candidate_codes]
    if fora:
        problemas.append(f"códigos fora das candidatas: {fora}")
    longos = [n for n, tam in lengths.items() if tam > teto[n]]
    if longos:
        problemas.append(f"acima do teto: {longos}")
    final, aparados = aparar_campos(out, template)
    return {
        "ok": not problemas,
        "erro": "; ".join(problemas),
        "aparados": aparados,
        "output_final": final,
        "lengths_final": field_lengths(final, template),
        "no_teto": [n for n, tam in lengths.items() if tam == teto[n]],
        "codes": clean_codes(raw, candidate_codes),
        "raw_codes": raw,
        "lengths": lengths,
        "output": out,
    }


def avisos(result: dict) -> list[str]:
    """Avisos para o stderr: corte pela gramática (tamanho igual ao máximo) e campo aparado no limite da professora."""
    if not result.get("ok"):
        return []
    linhas = [
        f"aviso: possível corte em {n} (tamanho igual ao máximo da gramática)" for n in result.get("no_teto", [])
    ]
    for n in result.get("aparados", []):
        linhas.append(
            f"aviso: {n} passou do limite e foi cortado de {result['lengths'][n]} "
            f"para {result['lengths_final'][n]} caracteres"
        )
    return linhas


def _post(url: str, body: dict) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
        return json.loads(resp.read())


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="plano.smoke")
    p.add_argument("--url", required=True)
    p.add_argument("--template", type=Path, required=True)
    p.add_argument("--candidatas", type=Path, required=True, help="JSON {codigo: descricao_oficial}")
    p.add_argument("--texto", required=True)
    p.add_argument("--turma", default="6º ano")
    p.add_argument("--etapa", default="1º bimestre")
    p.add_argument("--periodo", default=None, help="ex.: '30/11 a 04/12' (plano semanal)")
    args = p.parse_args(argv)

    template = load_template(args.template)
    candidatas = json.loads(args.candidatas.read_text(encoding="utf-8"))
    try:
        entradas = resolve_entradas(
            template, {"turma": args.turma, "etapa": args.etapa, "periodo": args.periodo}
        )
    except ValueError as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    body = {
        "messages": build_messages(template, candidatas, args.texto, entradas),
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "plano", "schema": request_schema(template, list(candidatas))},
        },
        "stream": False,
        "temperature": 0,
    }
    t0 = time.monotonic()
    try:
        resp = _post(args.url.rstrip("/") + "/v1/chat/completions", body)
    except (urllib.error.URLError, OSError, ValueError) as e:
        print(f"falha na requisição: {e}", file=sys.stderr)
        return 2
    wall_ms = round((time.monotonic() - t0) * 1000)
    content = resp["choices"][0]["message"]["content"]
    result = check_output(content, template, list(candidatas))
    result.update({"wall_ms": wall_ms, "usage": resp.get("usage"), "timings": resp.get("timings")})
    print(json.dumps(result, ensure_ascii=False, indent=2))
    for linha in avisos(result):
        print(linha, file=sys.stderr)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
