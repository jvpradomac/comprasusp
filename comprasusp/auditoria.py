"""Auditoria de dossiês já enviados: acha, em segundos, erros que passaram despercebidos.

Para que serve:
  1. Mostrar o ganho com números reais (quantos dossiês antigos tinham erro).
  2. Benchmark: a mesma checagem roda nos pacotes gerados pelo comprasusp,
     então dá para comparar "feito à mão" x "feito com a ferramenta".

O que confere em cada PDF:
  - Valor do ETP (inciso VI) igual ao valor total do cabeçalho da demanda.
  - Valor por extenso: lê o texto escrito à mão e converte de volta em número.
  - Tipo de bem marcado no TRP (☒ Consumo/Permanente) x item de despesa dos itens.
  - Lições dos erros (comprasusp/riscos.py): código que descreve outro produto
    (CODIGO_X_PEDIDO), medida do código diferente da pedida (NUMERO_X_CODIGO),
    produto controlado (PRODUTO_CONTROLADO) e termo de luxo (LUXO).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from comprasusp.documentos.extenso import extenso_para_numero, reais_por_extenso
from comprasusp.dossie import Dossie, extrair_texto, ler_texto, tipo_por_despesa
from comprasusp.precos.memorial import brl

RE_VALOR_ETP = re.compile(
    r"(?:valor\s+(?:total\s+)?estimad[oa]|estimativa\s+d[eo]\s+valor)[^$]{0,120}?R\$\s*([\d.]+,\d{2})\s*"
    r"(\(([^)]{3,300}?)(?:\)|\n\s*P[áa]gina|$))?",
    re.I | re.S,
)
RE_TIPO_TRP = re.compile(r"(☒|☑|\[x\]|\(x\))\s*Bem\s+(de\s+Consumo|Permanente)", re.I)


def _num(txt: str) -> float:
    return float(txt.replace(".", "").replace(",", "."))


@dataclass
class ErroDossie:
    tipo: str  # VALOR_DIVERGENTE | EXTENSO_ERRADO | EXTENSO_MAL_ESCRITO | TIPO_BEM | ILEGIVEL
    detalhe: str


@dataclass
class ResultadoDossie:
    arquivo: str
    numero: str | None
    erros: list[ErroDossie] = field(default_factory=list)


def auditar_texto(texto: str, arquivo: str = "") -> ResultadoDossie:
    texto = texto.replace("​", "")
    d: Dossie = ler_texto(texto, arquivo)
    res = ResultadoDossie(arquivo, d.numero)
    etp = d.texto_etp or ""

    achados = list(RE_VALOR_ETP.finditer(etp))
    m = next((x for x in achados if x.group(3)), achados[0] if achados else None)
    if m:
        v_etp = _num(m.group(1))
        if d.valor_total is not None and abs(v_etp - d.valor_total) > 0.009:
            res.erros.append(ErroDossie("VALOR_DIVERGENTE",
                                        f"ETP diz R$ {m.group(1)}, cabeçalho da demanda diz {brl(d.valor_total)}"))
        if m.group(3):
            escrito = " ".join(re.sub(r"P[áa]gina\s+\d+.*", "", m.group(3), flags=re.S).split())
            lido, problemas = extenso_para_numero(escrito)
            if problemas:
                res.erros.append(ErroDossie("EXTENSO_MAL_ESCRITO", f"R$ {m.group(1)} escrito como \"{escrito}\" "
                                                                   f"({'; '.join(problemas)}). Correto: {reais_por_extenso(v_etp)}"))
            elif lido is not None and abs(lido - v_etp) > 0.009:
                res.erros.append(ErroDossie("EXTENSO_ERRADO",
                                            f"R$ {m.group(1)} escrito como \"{escrito}\" (= {brl(lido)}). "
                                            f"Correto: {reais_por_extenso(v_etp)}"))

    marcados = {("permanente" if "perman" in g.lower() else "consumo") for _, g in RE_TIPO_TRP.findall(texto)}
    # vale o tipo de TODAS as despesas possíveis do item; só acusa se nenhuma combina com o TRP
    tipos_itens = {tipo_por_despesa(x) for i in d.itens for x in (i.item_despesa or "").split(",") if x.strip()} - {""}
    if len(marcados) == 1 and tipos_itens and tipos_itens <= {"consumo", "permanente"} and not (marcados & tipos_itens):
        res.erros.append(ErroDossie("TIPO_BEM", f"TRP marca bem {next(iter(marcados))}, mas o item de despesa é de "
                                                f"{', '.join(sorted(tipos_itens))}"))

    _licoes(d, res)
    return res


def _licoes(d: Dossie, res: ResultadoDossie) -> None:
    from comprasusp.riscos import conflitos_codigo, controlados, luxo, numeros_divergentes

    pedidos = []
    for it in d.itens:
        cat = it.descricao_grupo + " | " + " ; ".join(f"{k}: {v}" for k, v in it.caracteristicas.items())
        pedido = it.complemento or ""
        # complemento só com "especificações conforme TRP" não diz nada: usa a finalidade junto
        # (só quando a demanda tem um item; com vários, a finalidade fala de todos e confunde)
        if len(re.sub(r"(?i)especifica.*conforme.*", "", pedido)) < 25 and len(d.itens) == 1:
            pedido += " " + (d.finalidade or "")
        pedidos.append(pedido)
        if not pedido.strip():
            continue
        for c in conflitos_codigo(cat, pedido):
            res.erros.append(ErroDossie("CODIGO_X_PEDIDO", f"item {it.item}: {c}"))
        for n in numeros_divergentes(cat, pedido):
            res.erros.append(ErroDossie("NUMERO_X_CODIGO", f"item {it.item}: {n}"))
    texto = " ".join(pedidos) + " " + (d.finalidade or "")
    for t in sorted(set(controlados(texto))):
        res.erros.append(ErroDossie("PRODUTO_CONTROLADO", f"'{t}' costuma exigir licença ou registro (risco de deserta)"))
    for t in sorted(set(luxo(texto))):
        res.erros.append(ErroDossie("LUXO", f"termo '{t}' (art. 20 da Lei 14.133 veda artigo de luxo)"))


def auditar_pasta(pasta: str | Path) -> list[ResultadoDossie]:
    saida = []
    for pdf in sorted(Path(pasta).glob("*.pdf")):
        try:
            saida.append(auditar_texto(extrair_texto(pdf), pdf.name))
        except Exception as e:
            saida.append(ResultadoDossie(pdf.name, None, [ErroDossie("ILEGIVEL", str(e))]))
    return saida


def relatorio(resultados: list[ResultadoDossie]) -> str:
    com_erro = [r for r in resultados if r.erros]
    contagem: dict[str, int] = {}
    for r in com_erro:
        for e in r.erros:
            contagem[e.tipo] = contagem.get(e.tipo, 0) + 1
    linhas = ["# Auditoria de dossiês", "",
              f"{len(resultados)} dossiês lidos, {len(com_erro)} com pelo menos um ponto para conferir.", "",
              "Legenda: VALOR_DIVERGENTE = valor do ETP diferente do cabeçalho (pode ser ajuste posterior, mas a regra "
              "é bater); EXTENSO_* = valor por extenso errado ou mal escrito; TIPO_BEM = TRP marca consumo/permanente "
              "diferente do item de despesa; CODIGO_X_PEDIDO = o código escolhido descreve outro produto; "
              "NUMERO_X_CODIGO = medida do código diferente da pedida; PRODUTO_CONTROLADO = exige licença/registro; "
              "LUXO = termo de artigo de luxo.", "",
              "| Tipo | Ocorrências |", "|---|---|"]
    linhas += [f"| {k} | {v} |" for k, v in sorted(contagem.items(), key=lambda x: -x[1])]
    linhas += ["", "## Detalhes", ""]
    for r in com_erro:
        linhas.append(f"### Demanda {r.numero or r.arquivo}")
        linhas += [f"- **{e.tipo}**: {e.detalhe}" for e in r.erros]
        linhas.append("")
    return "\n".join(linhas)
