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


# ---------------------------------------------------------------------------
# Caminho inverso: ler um valor por extenso escrito à mão e conferir.
# Usado pela auditoria de dossiês antigos (comprasusp auditar-dossies).

def _sem_acento(txt: str) -> str:
    import unicodedata

    return unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode().lower()


_VAL_U = {_sem_acento(p): i for i, p in enumerate(UNIDADES)}
_VAL_U.update({"uma": 1, "duas": 2, "catorze": 14})
_VAL_T = {_sem_acento(p): i * 10 for i, p in enumerate(DEZENAS) if p}
_VAL_H = {_sem_acento(p): i * 100 for i, p in enumerate(CENTENAS) if p}
_VAL_H.update({"cem": 100, "duzentas": 200, "trezentas": 300, "quatrocentas": 400, "quinhentas": 500,
               "seiscentas": 600, "setecentas": 700, "oitocentas": 800, "novecentas": 900})


def _ler_inteiro(palavras: list[str]) -> tuple[int | None, list[str]]:
    problemas: list[str] = []
    total, grupo, ultimo = 0, 0, None  # ultimo: H, T, U
    anterior_e = False
    for p in palavras:
        if p == "e":
            if anterior_e:
                problemas.append("'e' repetido")
            anterior_e = True
            continue
        anterior_e = False
        if p in ("de",):
            continue
        if p in _VAL_H:
            if ultimo is not None:
                problemas.append(f"sequência inválida antes de '{p}'")
            grupo += _VAL_H[p]
            ultimo = "H"
        elif p in _VAL_T:
            if ultimo in ("T", "U"):
                problemas.append(f"sequência inválida antes de '{p}'")
            grupo += _VAL_T[p]
            ultimo = "T"
        elif p in _VAL_U:
            if ultimo == "U" or (ultimo == "T" and _VAL_U[p] >= 10):
                problemas.append(f"sequência inválida antes de '{p}'")
            grupo += _VAL_U[p]
            ultimo = "U"
        elif p == "mil":
            total += (grupo or 1) * 1000
            grupo, ultimo = 0, None
        elif p in ("milhao", "milhoes"):
            total += (grupo or 1) * 1_000_000
            grupo, ultimo = 0, None
        else:
            problemas.append(f"palavra desconhecida '{p}'")
            return None, problemas
    return total + grupo, problemas


def extenso_para_numero(texto: str) -> tuple[float | None, list[str]]:
    """Converte "mil e seiscentos reais e dois centavos" em 1600.02.

    Devolve (valor, problemas). Aceita vírgulas e "mil e ..." (variações de estilo
    corretas). Erros de escrita ("novescentos", "e e", "sessenta e trinta") entram
    em `problemas`; palavra desconhecida devolve valor None.
    """
    import re

    t = _sem_acento(texto).replace(",", " ").replace(".", " ")
    t = re.sub(r"[()]", " ", t)
    palavras = t.split()
    if "reais" in palavras or "real" in palavras:
        corte = next(i for i, p in enumerate(palavras) if p in ("reais", "real"))
        p_reais, resto = palavras[:corte], palavras[corte + 1:]
    elif any(p.startswith("centavo") for p in palavras):
        p_reais, resto = [], palavras
    else:
        p_reais, resto = palavras, []
    reais, problemas = _ler_inteiro(p_reais) if p_reais else (0, [])
    centavos = 0
    if resto:
        while resto and resto[0] == "e":
            resto = resto[1:]
        fim = next((i for i, p in enumerate(resto) if p.startswith("centavo")), None)
        if fim is not None:
            centavos, prob_c = _ler_inteiro(resto[:fim])
            problemas += prob_c
    if reais is None or centavos is None:
        return None, problemas
    return round(reais + centavos / 100, 2), problemas
