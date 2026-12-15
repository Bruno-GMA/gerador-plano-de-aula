"""Pipeline de geração (CLAUDE.md §6) com uma linha de log por geração (§7).

Fluxo: entradas → recuperação das habilidades → prompt e schema → llama-server em streaming → checagem e corte →
plano final com as descrições oficiais do banco → linha de log. A extração por SLM (§6.1) está fora por enquanto.
Só as gerações feitas na VPS (cliente e llama-server no mesmo host) contam como dado da fase 2.
"""
import fcntl
import json
import os
import re
import socket
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from plano import llama, logs
from plano.bncc import ler_versao
from plano.processo import AmostradorRss, achar_pid_llama, ler_cmdline, parametros_do_servidor
from plano.recuperacao import Indice, SemCandidatas, ano_da_turma
from plano.smoke import avisos, build_messages, check_output, resolve_entradas
from plano.template import ENTRADA_ROTULOS, TEMPLATES_DIR, load_template, request_schema

RAIZ = Path(__file__).resolve().parent.parent
_QUANT = re.compile(r"^(Q\d\w*|IQ\d\w*|F16|BF16|F32)$", re.IGNORECASE)


class EntradaInvalida(ValueError):
    """Entrada que não chega a ser uma geração: nada é gravado no log."""


class BancoInacessivel(RuntimeError):
    """Um dos SQLite não abriu. A mensagem diz qual banco e o caminho absoluto (sem dados da professora)."""

    def __init__(self, qual: str, caminho: Path, causa: Exception):
        self.qual, self.caminho = qual, Path(caminho).resolve()
        super().__init__(f"banco {qual} inacessível em {self.caminho}: {causa}")


@dataclass(frozen=True)
class Entrada:
    template: str
    turma: str
    texto: str
    etapa: str | None = None
    periodo: str | None = None


@dataclass(frozen=True)
class Config:
    url: str
    bncc_db: Path
    logs_db: Path
    k: int = 8
    llama_pid: int | None = None
    proc_root: Path = field(default_factory=lambda: Path(os.environ.get("PROC_ROOT") or "/proc"))
    build_info: Path = field(default_factory=lambda: Path(os.environ.get("BUILD_INFO") or "/opt/llama.cpp/current/build-info.json"))
    bench_lock: Path = field(default_factory=lambda: Path(os.environ.get("BENCH_LOCK") or "/tmp/gerador-bench.lock"))
    app_dir: Path = RAIZ
    templates_dir: Path = TEMPLATES_DIR
    host: str | None = None  # no contêiner, o hostname da VPS (o do contêiner não identifica a máquina)


@dataclass
class Resultado:
    status: str
    log_id: int | None
    plano: dict | None
    erro: str = ""
    avisos: list[str] = field(default_factory=list)


def modelo_e_quant(model_path: str) -> tuple[str, str | None]:
    nome = Path(model_path).name
    if nome.lower().endswith(".gguf"):
        nome = nome[: -len(".gguf")]
    base, _, ultimo = nome.rpartition("-")
    if base and _QUANT.match(ultimo):
        return base, ultimo
    return nome, None


def bench_em_execucao(lock: Path) -> bool:
    """True se o benchmark segura o lock agora. Não cria o arquivo."""
    try:
        fd = os.open(lock, os.O_RDONLY)
    except OSError:
        return False
    try:
        fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    else:
        fcntl.flock(fd, fcntl.LOCK_UN)
        return False
    finally:
        os.close(fd)


def _ler_texto(caminho: Path) -> str | None:
    try:
        return Path(caminho).read_text().strip() or None
    except OSError:
        return None


def _commit_llamacpp(build_info: Path, props: dict) -> str | None:
    try:
        return json.loads(Path(build_info).read_text())["commit"]
    except (OSError, ValueError, KeyError, TypeError):
        return props.get("build_info")


def _validar(entrada: Entrada, cfg: Config) -> tuple[dict, dict[str, str]]:
    arquivo = Path(cfg.templates_dir) / f"{entrada.template}.schema.json"
    if not arquivo.is_file():
        raise EntradaInvalida(f"modelo de plano inexistente: {entrada.template}")
    template = load_template(arquivo)
    try:
        ano_da_turma(entrada.turma)
        entradas = resolve_entradas(
            template, {"turma": entrada.turma, "etapa": entrada.etapa, "periodo": entrada.periodo}
        )
    except ValueError as e:
        raise EntradaInvalida(str(e)) from None
    if not entrada.texto.strip():
        raise EntradaInvalida("o texto livre está vazio")
    return template, entradas


def _plano_final(template: dict, entradas: dict[str, str], codigos: list[str], descricoes: dict[str, str],
                 final: dict, aparados: list[str] = ()) -> dict:
    """`aparado` = o código cortou o campo no limite da professora (a tela avisa: a frase pode ter ficado pela metade)."""
    meta = template["x-template"]
    return {
        "template_id": meta["id"],
        "cabecalho": {ENTRADA_ROTULOS[k]: v for k, v in entradas.items()},
        "habilidades": [{"codigo": c, "descricao_oficial": descricoes[c]} for c in codigos],
        "campos": [
            {"campo": n, "rotulo": meta["rotulos"][n], "texto": final.get(n, ""), "aparado": n in aparados}
            for n, p in template["properties"].items()
            if p.get("type") == "string"
        ],
    }


def gerar(entrada: Entrada, cfg: Config, ao_evento: Callable[[dict], None] | None = None) -> Resultado:
    """`ao_evento` recebe `candidatas` (depois da recuperação) e `trecho`s (saída do modelo); o `fim` é da CLI."""
    emitir = ao_evento or (lambda _evento: None)
    template, entradas = _validar(entrada, cfg)
    try:
        pid = cfg.llama_pid if cfg.llama_pid is not None else achar_pid_llama(cfg.proc_root)
    except ValueError as e:
        raise EntradaInvalida(str(e)) from None
    except OSError:
        pid = None

    try:
        indice = Indice.desde_db(cfg.bncc_db)
    except (sqlite3.Error, OSError) as e:
        raise BancoInacessivel("da BNCC", cfg.bncc_db, e) from e
    try:
        con = logs.abrir(cfg.logs_db)
    except (sqlite3.Error, OSError) as e:
        raise BancoInacessivel("de logs", cfg.logs_db, e) from e
    try:
        linha = {
            "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "host": cfg.host or socket.gethostname(),
            "app_commit": _ler_texto(Path(cfg.app_dir) / "VERSION"),
            "template_id": template["x-template"]["id"],
            "turma": entrada.turma,
            "etapa": entradas.get("etapa"),
            "periodo": entradas.get("periodo"),
            "input_text": entrada.texto,
            "extracted_params": None,
            "bncc_versao": ler_versao(cfg.bncc_db),
            "loadavg_1m": round(os.getloadavg()[0], 2),
            "bench_em_execucao": bench_em_execucao(cfg.bench_lock),
        }
        try:
            candidatas = indice.candidatas(entrada.texto, entrada.turma, cfg.k)
        except SemCandidatas as e:
            linha.update(status="sem_candidatas", erro=str(e))
            return Resultado("sem_candidatas", logs.gravar(con, linha), None, str(e))

        codigos = [c.codigo for c in candidatas]
        descricoes = {c.codigo: c.descricao_oficial for c in candidatas}
        linha["candidate_codes"] = [{"codigo": c.codigo, "score": round(c.score, 4)} for c in candidatas]
        emitir({"tipo": "candidatas",
                "habilidades": [{"codigo": c.codigo, "descricao_oficial": c.descricao_oficial} for c in candidatas]})
        linha.update(parametros_do_servidor(ler_cmdline(pid, cfg.proc_root)) if pid is not None
                     else {"threads": None, "thinking": None})

        body = {
            "messages": build_messages(template, descricoes, entrada.texto, entradas),
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "plano", "schema": request_schema(template, codigos)},
            },
            "temperature": 0,
        }
        amostrador = AmostradorRss(pid, cfg.proc_root)
        try:
            info = llama.props(cfg.url)
            modelo, quant = modelo_e_quant(info.get("model_path", ""))
            linha.update(
                model=modelo or None,
                quantization=quant,
                llamacpp_commit=_commit_llamacpp(cfg.build_info, info),
                ctx_size=(info.get("default_generation_settings") or {}).get("n_ctx"),
            )
            with amostrador:
                resposta = llama.chat_stream(
                    cfg.url, body, ao_trecho=lambda texto: emitir({"tipo": "trecho", "texto": texto}))
        except llama.ErroServidor as e:
            linha.update(status="erro_servidor", erro=str(e), peak_rss_mb=amostrador.pico_mb)
            linha["bench_em_execucao"] = linha["bench_em_execucao"] or bench_em_execucao(cfg.bench_lock)
            return Resultado("erro_servidor", logs.gravar(con, linha), None, str(e))
        # o benchmark pode ter começado durante a geração (ex.: 22:00): amostra de novo no fim
        linha["bench_em_execucao"] = linha["bench_em_execucao"] or bench_em_execucao(cfg.bench_lock)

        linha.update(llama.metricas(resposta))
        linha.update(peak_rss_mb=amostrador.pico_mb, output_json=resposta.content)
        try:
            check = check_output(resposta.content, template, codigos)
        except (AttributeError, TypeError) as e:  # JSON válido que não é um objeto
            check = {"ok": False, "erro": f"saída não é um objeto JSON: {e}"}
        if check.get("ok"):
            linha.update(
                raw_codes=check["raw_codes"], chosen_codes=check["codes"], output_final_json=check["output_final"],
                field_lengths=check["lengths"], aparados=check["aparados"], no_teto=check["no_teto"], status="ok",
            )
            plano = _plano_final(template, entradas, check["codes"], descricoes, check["output_final"], check["aparados"])
            return Resultado("ok", logs.gravar(con, linha), plano, "", avisos(check))
        for chave, coluna in (("raw_codes", "raw_codes"), ("codes", "chosen_codes"), ("lengths", "field_lengths")):
            if chave in check:
                linha[coluna] = check[chave]
        linha.update(status="saida_invalida", erro=check.get("erro") or "saída inválida")
        return Resultado("saida_invalida", logs.gravar(con, linha), None, linha["erro"])
    finally:
        con.close()
