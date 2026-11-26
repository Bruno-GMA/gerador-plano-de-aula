"""Teste de fumaça da geração restrita: um plano real no llama-server, conferindo enum, maxItems e maxLength.

Não é benchmark: tempos impressos são só informativos.

    python3 -m plano.smoke --url http://127.0.0.1:8080 \
      --template schemas/plano-unidade-neopolis.schema.json \
      --candidatas plano/exemplos/candidatas-noticia.json --texto "..."
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from plano.template import clean_codes, field_lengths, load_template, request_schema

TIMEOUT_S = 600


def build_messages(template: dict, candidatas: dict[str, str], texto: str, turma: str, etapa: str) -> list[dict]:
    meta = template["x-template"]
    alvo = meta["alvo_caracteres"]
    rotulos = meta["rotulos"]
    campos = "\n".join(f"- {campo}: {rotulos[campo]}" for campo in template["properties"])
    lista = "\n".join(f"{codigo}: {descricao}" for codigo, descricao in candidatas.items())
    system = (
        f"Você ajuda uma professora de {meta['componente']} a montar um plano de {meta['tipo']} "
        f"(um bimestre inteiro). Responda só com o JSON pedido.\n"
        f"Campos, nesta ordem:\n{campos}\n"
        f"Escolha de 1 a 3 habilidades da lista abaixo, as mais ligadas às atividades descritas; "
        f"elas são o objetivo geral do plano. Especificações são os pequenos passos para atingir essas habilidades.\n"
        f"Cada campo de texto deve ter no máximo {alvo} caracteres. Não cite nomes de alunos.\n"
        f"Habilidades candidatas (BNCC):\n{lista}"
    )
    user = f"Turma: {turma}. Etapa: {etapa}.\nComo pensei o bimestre:\n{texto}"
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
    return {
        "ok": not problemas,
        "erro": "; ".join(problemas),
        "codes": clean_codes(raw, candidate_codes),
        "raw_codes": raw,
        "lengths": lengths,
        "output": out,
    }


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
    args = p.parse_args(argv)

    template = load_template(args.template)
    candidatas = json.loads(args.candidatas.read_text(encoding="utf-8"))
    body = {
        "messages": build_messages(template, candidatas, args.texto, args.turma, args.etapa),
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
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
