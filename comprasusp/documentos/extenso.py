"""Valor por extenso em reais (ex.: 1.469,02 -> "mil quatrocentos e sessenta e nove reais e dois centavos").

Existe porque um dossiê real tinha "setenta e dois centavos" escrito para R$ ...,02.
Gerar por código elimina esse tipo de erro.
"""
from __future__ import annotations

UNIDADES = ["zero", "um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez", "onze", "doze",
            "treze", "quatorze", "quinze", "dezesseis", "dezessete", "dezoito", "dezenove"]
DEZENAS = ["", "", "vinte", "trinta", "quarenta", "cinquenta", "sessenta", "setenta", "oitenta", "noventa"]
CENTENAS = ["", "cento", "duzentos", "trezentos", "quatrocentos", "quinhentos", "seiscentos", "setecentos",
            "oitocentos", "novecentos"]


def _ate_999(n: int) -> str:
    if n == 0:
        return ""
    if n == 100:
        return "cem"
    c, resto = divmod(n, 100)
    partes = []
    if c:
        partes.append(CENTENAS[c])
    if resto:
        if resto < 20:
            partes.append(UNIDADES[resto])
        else:
            d, u = divmod(resto, 10)
            partes.append(DEZENAS[d] + (f" e {UNIDADES[u]}" if u else ""))
    return " e ".join(partes)


def inteiro_por_extenso(n: int) -> str:
    if n == 0:
        return "zero"
    grupos = []
    escalas = [("", ""), ("mil", "mil"), ("milhão", "milhões"), ("bilhão", "bilhões")]
    i = 0
    while n > 0:
        n, g = divmod(n, 1000)
        grupos.append((g, i))
        i += 1
    partes = []
    for g, esc in reversed(grupos):
        if g == 0:
            continue
        sing, plur = escalas[esc]
        if esc == 1:
            txt = "mil" if g == 1 else f"{_ate_999(g)} mil"
        elif esc >= 2:
            txt = f"{_ate_999(g)} {sing if g == 1 else plur}"
        else:
            txt = _ate_999(g)
        partes.append((g, esc, txt))
    # conector: "e" antes do último grupo quando ele é < 100 ou centena redonda
    saida = ""
    for idx, (g, esc, txt) in enumerate(partes):
        if idx == 0:
            saida = txt
        elif idx == len(partes) - 1 and (g < 100 or g % 100 == 0):
            saida += " e " + txt
        else:
            saida += " " + txt
    return saida


def reais_por_extenso(valor: float) -> str:
    centavos_total = round(valor * 100)
    reais, centavos = divmod(centavos_total, 100)
    partes = []
    if reais:
        txt = inteiro_por_extenso(reais)
        de = " de" if reais % 1_000_000 == 0 and reais >= 1_000_000 else ""
        partes.append(f"{txt}{de} {'real' if reais == 1 else 'reais'}")
    if centavos:
        partes.append(f"{inteiro_por_extenso(centavos)} {'centavo' if centavos == 1 else 'centavos'}")
    if not partes:
        return "zero real"
    return " e ".join(partes)
