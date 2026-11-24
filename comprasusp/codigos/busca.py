"""Busca de códigos para um item.

Problema da reunião: achar o código certo é a parte mais demorada. Cada item
precisa de VÁRIOS códigos que conversem entre si: o CATMAT do Compras.gov, o
Cód.Mat. e o Cód.Bem da USP, a classe e o item de despesa.

Como esta busca ajuda:
  1. Catálogo local (`dados/catalogo_usado.csv`): itens que o PME já comprou.
     Se algo parecido já passou, a combinação inteira de códigos vem pronta.
     É a fonte mais confiável, porque já foi aceita pela Seção de Compras.
  2. Compras.gov (online): candidatos de CATMAT pela descrição, quando o item
     é novo para o departamento.

O resultado é uma lista ordenada de candidatos com a "nota" de semelhança.
Quem escolhe é a pessoa (ou o Claude, explicando o porquê), nunca o script sozinho.
"""
from __future__ import annotations

import csv
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from rapidfuzz import fuzz

RAIZ = Path(__file__).resolve().parents[2]
CATALOGO_PADRAO = RAIZ / "dados" / "catalogo_usado.csv"

PALAVRAS_VAZIAS = {"de", "da", "do", "das", "dos", "para", "com", "e", "em", "a", "o", "tipo", "unidade"}


def normalizar(txt: str) -> str:
    txt = unicodedata.normalize("NFKD", txt or "").encode("ascii", "ignore").decode().lower()
    txt = re.sub(r"[^a-z0-9,.]+", " ", txt)
    return " ".join(p for p in txt.split() if p not in PALAVRAS_VAZIAS)


@dataclass
class Candidato:
    origem: str  # "catalogo_pme" ou "comprasgov"
    nota: float  # 0 a 100
    descricao: str
    catmat: int | None = None
    cod_mat: int | None = None
    cod_bem: int | None = None
    classe: int | None = None
    cod_contabiliza: int | None = None
    item_despesa: str | None = None
    tipo_bem: str | None = None
    unidade: str | None = None
    preco_referencia: float | None = None
    demanda: str | None = None
    pdm: int | None = None
    extra: dict = field(default_factory=dict)


def _int(v):
    try:
        return int(v) if str(v).strip() else None
    except ValueError:
        return None


def carregar_catalogo(caminho: str | Path = CATALOGO_PADRAO) -> list[dict]:
    caminho = Path(caminho)
    if not caminho.exists():
        return []
    with caminho.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def buscar_local(texto: str, catalogo: list[dict] | None = None, limite: int = 8, nota_minima: float = 45) -> list[Candidato]:
    catalogo = carregar_catalogo() if catalogo is None else catalogo
    alvo = normalizar(texto)
    # Medidas da busca (ex.: "9v", "12v", "aaa") pesam mais: errar a medida é errar o item.
    medidas = [p for p in alvo.split() if any(ch.isdigit() for ch in p)]
    saida = []
    for l in catalogo:
        base = normalizar(l.get("descricao", "") + " " + l.get("caracteristicas", ""))
        nota = max(fuzz.token_set_ratio(alvo, base), fuzz.partial_ratio(alvo, normalizar(l.get("descricao", ""))))
        if medidas:
            achou = sum(1 for m in medidas if f" {m} " in f" {base} " or m.replace(",", ".") in base)
            nota = min(100.0, nota + 10 * achou / len(medidas)) if achou else nota - 15
        if nota < nota_minima:
            continue
        saida.append(Candidato(
            origem="catalogo_pme", nota=round(nota, 1), descricao=l.get("descricao", ""),
            catmat=_int(l.get("catmat")), cod_mat=_int(l.get("cod_mat")), cod_bem=_int(l.get("cod_bem")),
            classe=_int(l.get("classe")), cod_contabiliza=_int(l.get("cod_contabiliza")),
            item_despesa=l.get("item_despesa") or None, tipo_bem=l.get("tipo_bem") or None,
            unidade=l.get("unidade") or None,
            preco_referencia=float(l["preco_unitario"]) if l.get("preco_unitario") else None,
            demanda=l.get("demanda"), extra={"caracteristicas": l.get("caracteristicas", "")},
        ))
    saida.sort(key=lambda c: c.nota, reverse=True)
    return saida[:limite]


def buscar_comprasgov(texto: str, api=None, limite: int = 10) -> list[Candidato]:
    """Candidatos CATMAT online. A API busca por trecho; tentamos o texto e a 1ª palavra-chave."""
    from comprasusp.comprasgov_api import ComprasGov

    api = api or ComprasGov()
    alvo = normalizar(texto)
    termos = [texto]
    palavras = alvo.split()
    if palavras:
        termos.append(palavras[0])
    vistos: dict[int, Candidato] = {}
    for termo in termos:
        for r in api.buscar_material(termo):
            cod = _int(r.get("codigoItem"))
            if cod is None or cod in vistos:
                continue
            desc = r.get("descricaoItem") or ""
            nota = fuzz.token_set_ratio(alvo, normalizar(desc + " " + (r.get("nomePdm") or "")))
            vistos[cod] = Candidato(
                origem="comprasgov", nota=round(nota, 1), descricao=desc, catmat=cod,
                classe=None, pdm=_int(r.get("codigoPdm")),
                extra={"nomePdm": r.get("nomePdm"), "classe_federal": r.get("codigoClasse"),
                       "nomeClasse": r.get("nomeClasse"), "sustentavel": r.get("itemSustentavel")},
            )
        if len(vistos) >= limite * 3:
            break
    return sorted(vistos.values(), key=lambda c: c.nota, reverse=True)[:limite]


def buscar(texto: str, online: bool = True, api=None, catalogo=None) -> tuple[list[Candidato], list[Candidato], str | None]:
    """Busca nas duas fontes. Retorna (locais, online, aviso_de_erro)."""
    locais = buscar_local(texto, catalogo)
    remotos: list[Candidato] = []
    aviso = None
    if online:
        try:
            remotos = buscar_comprasgov(texto, api)
        except Exception as e:  # rede bloqueada, API fora do ar
            aviso = f"Compras.gov indisponível: {e}"
    return locais, remotos, aviso
