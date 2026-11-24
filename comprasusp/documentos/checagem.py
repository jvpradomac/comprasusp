"""Checagem automática do pacote (instrucoes/regras-compras.md, itens que dá para conferir por código).

O que a máquina confere bem: números, valores, extenso, tipo de bem, DFD,
códigos, orçamentos, incisos vazios, marcas. O que fica para o Claude e para
a pessoa: se o texto é específico, se cada requisito tem motivo (itens 9, 14, 15).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from comprasusp.codigos.conferir import conferir_item
from comprasusp.documentos.extenso import reais_por_extenso
from comprasusp.especificacao.verificador import verificar
from comprasusp.modelo import Demanda
from comprasusp.precos.memorial import brl
from comprasusp.precos.pesquisa import avaliar

INCISOS = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII"]
OBRIGATORIOS = ["I", "IV", "VI", "VIII"]
RE_VALOR = re.compile(r"R\$\s?([\d.]+,\d{2})")


@dataclass
class Linha:
    n: int
    regra: str
    status: str  # OK | ALERTA | FALTA | MANUAL
    detalhe: str


def _num(txt: str) -> float:
    return float(txt.replace(".", "").replace(",", "."))


def _texto(demanda: Demanda, doc: str) -> dict:
    return (demanda.textos or {}).get(doc) or {}


def checar(demanda: Demanda, catalogo: list[dict] | None = None) -> list[Linha]:
    etp = {str(k): str(v or "") for k, v in _texto(demanda, "etp").items()}
    trp = {str(k): str(v or "") for k, v in _texto(demanda, "trp").items()}
    tudo_etp = "\n".join(etp.values()).lower()
    out: list[Linha] = []
    total = demanda.valor_total

    # 1. quantidades
    falhas = []
    for i, it in enumerate(demanda.itens, 1):
        q = f"{it.quantidade:g}"
        if etp.get("V") and q not in etp["V"]:
            falhas.append(f"item {i}: quantidade {q} não aparece no inciso V")
        if trp.get("4") and q not in trp["4"]:
            falhas.append(f"item {i}: quantidade {q} não aparece no TRP campo 4")
    out.append(Linha(1, "Quantidades iguais em TRP, ETP e Itens", "ALERTA" if falhas else ("OK" if etp and trp else "MANUAL"),
                     "; ".join(falhas) or ("conferido" if etp and trp else "textos ainda não redigidos")))

    # 2 e 3. valor e extenso
    if total is None:
        out.append(Linha(2, "Valor total igual em ETP, memorial e Mercúrio", "FALTA", "há item sem preço estimado (rode o memorial)"))
        out.append(Linha(3, "Extenso bate com o número", "MANUAL", "sem valor total"))
    else:
        problemas = []
        valores_vi = [_num(v) for v in RE_VALOR.findall(etp.get("VI", ""))]
        if etp.get("VI") and total not in valores_vi:
            problemas.append(f"inciso VI cita {valores_vi or 'nenhum valor'}, total calculado é {total:.2f}")
        if demanda.valor_total_mercurio is not None and abs(demanda.valor_total_mercurio - total) > 0.005:
            problemas.append(f"Mercúrio tem {demanda.valor_total_mercurio:.2f}, memorial tem {total:.2f}")
        out.append(Linha(2, "Valor total igual em ETP, memorial e Mercúrio", "ALERTA" if problemas else "OK",
                         "; ".join(problemas) or brl(total)))
        extenso = reais_por_extenso(total)
        if etp.get("VI"):
            ok = extenso.lower() in etp["VI"].lower()
            out.append(Linha(3, "Extenso bate com o número", "OK" if ok else "ALERTA",
                             f"esperado: '{extenso}'" if not ok else extenso))
        else:
            out.append(Linha(3, "Extenso bate com o número", "MANUAL", f"use: '{extenso}'"))

    # 4. especificação ETP x TRP (números técnicos do TRP item 2 aparecem no ETP?)
    nums_trp = set(re.findall(r"\d+(?:,\d+)?\s?(?:v|mah|mm|w|kg|a|hz)\b", trp.get("2", "").lower()))
    faltam = [n for n in nums_trp if n not in tudo_etp]
    out.append(Linha(4, "Especificação igual no ETP e no TRP", "ALERTA" if faltam else ("OK" if nums_trp else "MANUAL"),
                     f"medidas do TRP ausentes no ETP: {', '.join(sorted(faltam))}" if faltam else
                     ("medidas conferidas" if nums_trp else "conferir manualmente")))

    # 5. tipo de bem
    tipos = {it.tipo_bem for it in demanda.itens}
    cab = trp.get("tipo_bem", "").lower()
    prob5 = []
    if cab:
        if "permanente" in cab and tipos != {"permanente"}:
            prob5.append(f"TRP marca permanente, itens são {tipos}")
        if "consumo" in cab and tipos != {"consumo"}:
            prob5.append(f"TRP marca consumo, itens são {tipos}")
    for i, it in enumerate(demanda.itens, 1):
        for a in conferir_item(it, catalogo=catalogo or []):
            if a.regra.startswith("Tipo de bem") and a.status != "OK":
                prob5.append(f"item {i}: {a.detalhe}")
    out.append(Linha(5, "Tipo de bem coerente", "ALERTA" if prob5 else "OK", "; ".join(prob5) or ", ".join(sorted(tipos))))

    # 6. DFD
    if not demanda.dfd and not demanda.justificativa_fora_pca:
        out.append(Linha(6, "DFD ou justificativa fora do PCA", "FALTA", "nenhum dos dois na ficha"))
    elif demanda.dfd and etp.get("IX") and demanda.dfd.split("-")[-1] not in etp["IX"]:
        out.append(Linha(6, "DFD ou justificativa fora do PCA", "ALERTA", f"inciso IX não cita o DFD {demanda.dfd}"))
    else:
        out.append(Linha(6, "DFD ou justificativa fora do PCA", "OK", demanda.dfd or "justificativa presente"))

    # 7. verba
    v = (demanda.verba or "").lower()
    chave = v.split()[-1] if v else ""
    lug = [n for n, t in [("ETP", tudo_etp), ("TRP", " ".join(trp.values()).lower())] if t and chave and chave not in t]
    out.append(Linha(7, "Verba igual em ETP, TRP e finalidade", "ALERTA" if lug else ("OK" if etp else "MANUAL"),
                     f"verba '{demanda.verba}' não citada em {', '.join(lug)}" if lug else demanda.verba or ""))

    # 8. marcas
    aps = []
    for i, it in enumerate(demanda.itens, 1):
        aps += [f"item {i}: {a.trecho}" for a in verificar(it.descricao, it.requisitos, tipo_bem=it.tipo_bem) if a.nivel == "RESTRITIVO"]
    out.append(Linha(8, "Sem marca ou requisito de um fabricante só", "ALERTA" if aps else "OK", "; ".join(aps) or "nenhum apontamento"))
    out.append(Linha(9, "Cada requisito do TRP item 2 tem motivo de uso", "MANUAL", "revisão do Claude/servidor (/advogado-do-diabo)"))

    # 10 e 11. orçamentos
    p10, p11 = [], []
    for i, it in enumerate(demanda.itens, 1):
        for a in avaliar(it.preco_estimado, None, it.orcamentos, validade_dias=92):
            if a.tipo in ("POUCOS_ORCAMENTOS", "ORCAMENTO_VELHO"):
                p10.append(f"item {i}: {a.detalhe}")
            if a.tipo == "FONTE_PROIBIDA":
                p11.append(f"item {i}: {a.detalhe}")
        if any(o.frete is None for o in it.orcamentos):
            p10.append(f"item {i}: orçamento sem frete")
    out.append(Linha(10, "Três orçamentos recentes com frete", "ALERTA" if p10 else "OK", "; ".join(p10) or "ok"))
    out.append(Linha(11, "Nenhum orçamento de marketplace", "FALTA" if p11 else "OK", "; ".join(p11) or "ok"))

    # 12. códigos
    p12 = []
    for i, it in enumerate(demanda.itens, 1):
        p12 += [f"item {i}: {a}" for a in conferir_item(it, catalogo=catalogo or []) if a.status == "FALTA"]
    out.append(Linha(12, "Códigos preenchidos e coerentes", "FALTA" if p12 else "OK", "; ".join(p12) or "ok (rode `conferir-codigos` para detalhes)"))

    # 13. incisos
    vazios = [i for i in OBRIGATORIOS if not etp.get(i, "").strip()]
    outros = [i for i in INCISOS if i not in OBRIGATORIOS and not etp.get(i, "").strip()]
    st = "FALTA" if vazios else ("ALERTA" if outros else "OK")
    det = (f"obrigatórios vazios: {', '.join(vazios)}. " if vazios else "") + (f"sem texto: {', '.join(outros)}" if outros else "")
    out.append(Linha(13, "Incisos obrigatórios do ETP", st, det or "todos preenchidos"))

    # 14. uso concreto no inciso I
    local = (demanda.local_uso or "").lower()
    termo = next((p for p in re.split(r"[ ,;]+", local) if len(p) > 3), "")
    i1 = etp.get("I", "").lower()
    ok14 = bool(i1) and (not termo or termo in i1 or "laborat" in i1 or "sala" in i1)
    out.append(Linha(14, "Inciso I cita o uso concreto", "OK" if ok14 else ("ALERTA" if i1 else "MANUAL"),
                     "cita local/uso" if ok14 else f"inciso I não menciona '{demanda.local_uso}'"))
    out.append(Linha(15, "Nenhum inciso genérico", "MANUAL", "revisão do Claude/servidor"))
    return out


def relatorio_md(linhas: list[Linha]) -> str:
    s = ["# Relatório de checagem", "", "| # | Regra | Status | Detalhe |", "|---|---|---|---|"]
    for l in linhas:
        s.append(f"| {l.n} | {l.regra} | {l.status} | {l.detalhe.replace('|', '/')} |")
    return "\n".join(s)
