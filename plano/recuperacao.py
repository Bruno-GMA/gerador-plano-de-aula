"""Recuperação das habilidades candidatas (BM25 em memória sobre o recorte da BNCC).

Do texto livre da professora e da turma, devolve ~5 a 8 habilidades para o `enum` da geração restrita.
Só biblioteca padrão. Quem escolhe os códigos finais é o modelo; aqui só se reduz o universo.
"""
import argparse
import json
import math
import re
import sqlite3
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

K1 = 1.5
B = 0.75

STOPWORDS = frozenset(
    """
    uma uns umas por para com sem sob sobre entre ate apos como mais menos muito muita muitos muitas
    seu sua seus suas dele dela deles delas este esta estes estas esse essa esses essas isso isto aquele aquela
    que quem qual quais quando onde porque pois mas porem tambem ainda So sao era foi ser tem ter ja
    nos nas aos das dos num numa nuns numas pelo pela pelos pelas
    turma aula aulas bimestre semana vai vou vamos fim trabalhar
    """.lower().split()
)

# (terminação, troca, tamanho mínimo da palavra). Conferido contra o vocabulário do dataset (dados-2026.08): cada
# par singular/plural que aparece nele cai no mesmo token. A primeira regra que casar vale.
_PLURAIS = (
    ("oes", "ao", 5),
    ("aes", "ao", 5),
    ("ais", "al", 5),
    ("eis", "el", 5),
    ("zes", "z", 5),
    ("ores", "or", 5),
    ("ares", "ar", 5),
    ("eres", "er", 5),
    ("ns", "m", 4),
    ("s", "", 4),
)
# único plural em -ais do dataset cujo singular não termina em -al
_EXCECOES = {"haicais": "haicai"}


class SemCandidatas(ValueError):
    """Nenhuma habilidade do ano casou com o texto (a interface deve pedir mais detalhes)."""


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")


def _singular(palavra: str) -> str:
    if palavra in _EXCECOES:
        return _EXCECOES[palavra]
    for fim, troca, minimo in _PLURAIS:
        if len(palavra) >= minimo and palavra.endswith(fim):
            return palavra[: len(palavra) - len(fim)] + troca
    return palavra


def tokens(texto: str) -> list[str]:
    """Palavras úteis para a busca: sem acento, minúsculas, sem stopwords nem palavras curtas, plural simplificado."""
    saida = []
    for palavra in re.findall(r"[a-z0-9]+", _sem_acento(texto)):
        if len(palavra) < 3 or palavra in STOPWORDS:
            continue
        singular = _singular(palavra)
        if singular not in STOPWORDS:
            saida.append(singular)
    return saida


def ano_da_turma(turma: str) -> int:
    m = re.fullmatch(r"\s*([67])\s*º\s*ano\s*", turma.lower())
    if not m:
        raise ValueError(f"turma inválida: {turma!r} (use '6º ano' ou '7º ano')")
    return int(m.group(1))


@dataclass(frozen=True)
class Habilidade:
    codigo: str
    anos: frozenset[int]
    descricao_oficial: str
    contexto: str = ""

    @property
    def texto_busca(self) -> str:
        return f"{self.descricao_oficial} {self.contexto}"


@dataclass(frozen=True)
class Candidata:
    codigo: str
    descricao_oficial: str
    score: float


class Indice:
    def __init__(self, habilidades: list[Habilidade]):
        self.habilidades = list(habilidades)
        docs = [tokens(h.texto_busca) for h in self.habilidades]
        self._tf = [Counter(d) for d in docs]
        self._tam = [len(d) for d in docs]
        self._media = (sum(self._tam) / len(docs)) if docs else 0.0
        self._df = Counter(t for d in docs for t in set(d))
        self._n = len(docs)

    @classmethod
    def desde_db(cls, db_path: Path) -> "Indice":
        # as_uri() escapa '#', '?', '%' e espaços; sem isso o sqlite pode abrir (e criar) outro arquivo
        con = sqlite3.connect(Path(db_path).resolve().as_uri() + "?mode=ro", uri=True)
        try:
            linhas = con.execute(
                "SELECT codigo, ano, descricao_oficial, pratica_de_linguagem, campo_de_atuacao, "
                "objeto_de_conhecimento FROM habilidade ORDER BY codigo"
            ).fetchall()
        finally:
            con.close()
        habilidades = [
            Habilidade(
                codigo,
                frozenset(int(a) for a in ano.split(",") if a),
                descricao,
                "; ".join(p for p in (pratica, campo, objeto) if p),
            )
            for codigo, ano, descricao, pratica, campo, objeto in linhas
        ]
        return cls(habilidades)

    def codigos_do_ano(self, ano: int) -> set[str]:
        return {h.codigo for h in self.habilidades if ano in h.anos}

    def _score(self, i: int, consulta: set[str]) -> float:
        score = 0.0
        for termo in consulta:
            f = self._tf[i].get(termo, 0)
            if not f:
                continue
            df = self._df[termo]
            idf = math.log(1 + (self._n - df + 0.5) / (df + 0.5))
            norma = K1 * (1 - B + B * self._tam[i] / self._media)
            score += idf * f * (K1 + 1) / (f + norma)
        return score

    def candidatas(self, texto: str, turma: str, k: int = 8) -> list[Candidata]:
        ano = ano_da_turma(turma)
        consulta = set(tokens(texto))
        if not consulta:
            raise SemCandidatas("o texto não tem palavras úteis para a busca")
        pontuadas = []
        for i, h in enumerate(self.habilidades):
            if ano not in h.anos:
                continue
            score = self._score(i, consulta)
            if score > 0:
                pontuadas.append((-score, h.codigo, h))
        if not pontuadas:
            raise SemCandidatas("nenhuma habilidade do ano casou com o texto")
        pontuadas.sort(key=lambda t: (t[0], t[1]))
        return [Candidata(h.codigo, h.descricao_oficial, -neg) for neg, _, h in pontuadas[:k]]


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="plano.recuperacao")
    p.add_argument("--db", type=Path, required=True)
    p.add_argument("--turma", required=True, help="'6º ano' ou '7º ano'")
    p.add_argument("--texto", required=True)
    p.add_argument("-k", type=int, default=8)
    p.add_argument("--saida", type=Path, help="grava {codigo: descricao_oficial} (formato do --candidatas do plano.smoke)")
    args = p.parse_args(argv)
    try:
        indice = Indice.desde_db(args.db)
    except (sqlite3.Error, OSError) as e:
        print(f"erro ao abrir o banco {args.db}: {e}", file=sys.stderr)
        return 3
    try:
        candidatas = indice.candidatas(args.texto, args.turma, args.k)
    except SemCandidatas as e:
        print(f"{e}. Descreva um pouco mais (gênero textual, atividades, o que os alunos vão fazer).", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    for c in candidatas:
        print(f"{c.score:5.2f} {c.codigo} {c.descricao_oficial[:90]}")
    if args.saida:
        args.saida.write_text(
            json.dumps({c.codigo: c.descricao_oficial for c in candidatas}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
