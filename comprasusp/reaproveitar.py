"""Reaproveitar uma demanda antiga como ponto de partida.

Muitas compras do PME se repetem todo ano (pilhas, reagentes, ferramentas).
Em vez de começar do zero, este módulo lê o dossiê PDF da compra anterior e
monta o YAML da nova demanda já com itens, códigos, características e os
textos do ETP antigo. A pessoa só atualiza quantidades, orçamentos (novos,
dos últimos 3 meses) e o que mudou no uso.

Os orçamentos e preços NÃO são copiados: preço velho é exatamente o que faz a
compra ficar deserta.
"""
from __future__ import annotations

import re

from comprasusp.dossie import Dossie, ItemDossie, tipo_por_despesa
from comprasusp.modelo import Codigos, Demanda, Item

ROMANOS = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII"]
RE_INCISO = re.compile(r"^\s*(XIII|XII|XI|X|IX|VIII|VII|VI|V|IV|III|II|I)\s*[-–.]\s+(.*)$")
RE_RODAPE = re.compile(r"^(Página \d+ de \d+|Documento assinado|Demanda 20\d+ - Página|UNIVERSIDADE DE SÃO PAULO)", re.I)


def incisos_etp(texto_etp: str) -> dict[str, str]:
    """Separa o texto do ETP antigo por inciso (I a XIII). O título do inciso é descartado."""
    blocos: dict[str, list[str]] = {}
    esperado = 0
    atual = None
    titulo = False
    for linha in texto_etp.splitlines():
        if RE_RODAPE.match(linha.strip()):
            continue
        if re.match(r"\s*(TERMO DE REFER|AN[ÁA]LISE DE RISCO|MEMORIAL)", linha, re.I):
            break  # acabou o ETP
        m = RE_INCISO.match(linha)
        if m and ROMANOS.index(m.group(1)) >= esperado:  # só avança (evita confundir com listas no texto)
            atual = m.group(1)
            blocos[atual] = []
            esperado = ROMANOS.index(atual) + 1
            titulo = True  # o título pode continuar nas linhas seguintes, até terminar em "."
            if m.group(2).rstrip().endswith("."):
                titulo = False
            continue
        if atual is None:
            continue
        if titulo:
            if linha.rstrip().endswith("."):
                titulo = False
            continue
        blocos[atual].append(linha.strip())
    return {k: " ".join(" ".join(v).split()) for k, v in blocos.items() if " ".join(v).strip()}


def _item(it: ItemDossie) -> Item:
    requisitos = [f"{k.title()}: {v}" for k, v in it.caracteristicas.items() if k != "UNIDADE DE COMPRA"]
    despesa = (it.item_despesa or "").split(",")[0].strip() or None
    return Item(
        descricao=it.descricao_curta() or it.descricao_grupo,
        quantidade=it.quantidade,
        unidade=it.unidade,
        tipo_bem=tipo_por_despesa(despesa) or "consumo",
        requisitos=requisitos + ([f"Complemento anterior: {it.complemento}"] if it.complemento else []),
        codigos=Codigos(catmat=it.catmat, cod_mat=it.cod_mat, cod_bem=it.cod_bem, classe=it.classe,
                        cod_contabiliza=it.cod_contabiliza, item_despesa=despesa),
        orcamentos=[],
        preco_estimado=None,
    )


def demanda_de_dossie(d: Dossie, com_textos: bool = True) -> Demanda:
    textos = {}
    if com_textos and d.texto_etp:
        etp = incisos_etp(d.texto_etp)
        for k in ("V", "VI", "IX"):  # o gerador recalcula com os dados novos
            etp.pop(k, None)
        textos = {"etp": etp, "trp": {}, "arp": []}
    return Demanda(
        finalidade=d.finalidade or "",
        necessidade="ATUALIZAR: o que mudou desde a compra anterior " + (d.numero or ""),
        verba="ATUALIZAR",
        itens=[_item(i) for i in d.itens],
        dfd=None,  # DFD é do PCA do ano: nunca reaproveitar
        textos=textos,
    )
