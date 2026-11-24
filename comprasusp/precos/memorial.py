"""Memorial de orçamentos: transforma os orçamentos em preço estimado.

Método (configurável em `politica`):
  - Preço de cada orçamento = preço unitário + frete rateado pela quantidade.
  - Orçamentos de varejo recebem a margem (padrão +30%) para não ficar deserta.
  - Preço estimado = mediana dos orçamentos ajustados (ou média, ou menor).
  - Se houver referência do Compras.gov, ela entra no texto como comparação.

O texto gerado vai para o anexo/memorial e para o inciso VI do ETP.
"""
from __future__ import annotations

import statistics
from dataclasses import dataclass

from comprasusp.modelo import Demanda, Item


@dataclass
class Politica:
    margem_varejo: float = 0.30
    criterio: str = "media"  # media (prática do PME) | mediana | menor


def preco_ajustado(o, quantidade: float, politica: Politica) -> float:
    frete_unit = (o.frete or 0) / quantidade if quantidade else 0
    base = o.preco_unitario + frete_unit
    if o.fonte == "varejo":
        base *= 1 + politica.margem_varejo
    return round(base, 2)


def estimar_item(item: Item, politica: Politica | None = None) -> float | None:
    politica = politica or Politica()
    if not item.orcamentos:
        return item.preco_estimado
    valores = [preco_ajustado(o, item.quantidade, politica) for o in item.orcamentos]
    if politica.criterio == "media":
        v = statistics.fmean(valores)
    elif politica.criterio == "menor":
        v = min(valores)
    else:
        v = statistics.median(valores)
    return round(v, 2)


def brl(v: float | None) -> str:
    if v is None:
        return "—"
    s = f"{v:,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def gerar_memorial(demanda: Demanda, politica: Politica | None = None, referencias: dict | None = None,
                   aplicar: bool = True) -> str:
    """Gera o memorial em markdown. Com aplicar=True grava preco_estimado em cada item."""
    politica = politica or Politica()
    referencias = referencias or {}
    linhas = ["# Memorial de orçamentos", ""]
    nome_criterio = {"media": "média", "mediana": "mediana", "menor": "menor valor"}.get(politica.criterio, politica.criterio)
    linhas.append(f"Critério: {nome_criterio} dos orçamentos com frete incluído. "
                  f"Orçamentos de varejo acrescidos de {politica.margem_varejo:.0%} para refletir o preço praticado "
                  f"em compras públicas e evitar compra deserta.")
    linhas.append("")
    for n, item in enumerate(demanda.itens, 1):
        linhas.append(f"## Item {n}: {item.descricao}")
        linhas.append("")
        linhas.append(f"Quantidade: {item.quantidade:g} {item.unidade}")
        linhas.append("")
        if item.orcamentos:
            linhas.append("| Fornecedor | Fonte | Data | Unitário | Frete | Unitário ajustado |")
            linhas.append("|---|---|---|---|---|---|")
            for o in item.orcamentos:
                linhas.append(f"| {o.fornecedor} | {o.fonte} | {o.data or '—'} | {brl(o.preco_unitario)} | "
                              f"{brl(o.frete)} | {brl(preco_ajustado(o, item.quantidade, politica))} |")
            linhas.append("")
        est = estimar_item(item, politica)
        if aplicar and est is not None:
            item.preco_estimado = est
        linhas.append(f"**Preço unitário estimado: {brl(est)}**  ")
        linhas.append(f"**Total do item: {brl(round(est * item.quantidade, 2) if est else None)}**")
        ref = referencias.get(n) or referencias.get(str(n))
        if ref and getattr(ref, "mediana", None):
            linhas.append("")
            linhas.append(f"Referência Compras.gov (CATMAT {item.codigos.catmat}): mediana {brl(ref.mediana)}, "
                          f"faixa {brl(ref.minimo)} a {brl(ref.maximo)}, {ref.n} registros nos últimos 12 meses.")
        linhas.append("")
    total = demanda.valor_total
    linhas.append(f"## Valor total estimado: {brl(total)}")
    return "\n".join(linhas)
