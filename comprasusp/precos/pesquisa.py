"""Pesquisa de preços e alertas de "caro demais" / "vai ficar deserta".

Regras que vieram da reunião:
  - 3 orçamentos, com frete incluído. Sem Shopee/Mercado Livre.
  - O preço de varejo costuma ficar abaixo do que o fornecedor de licitação
    aceita; por isso o PME aplica ~30% de margem sobre o varejo para a compra
    não ficar deserta (ninguém ofertar).
  - O PNCP/Compras.gov (preços que outros órgãos pagaram) serve de referência.

Este módulo:
  1. Busca no Compras.gov os preços praticados para o CATMAT do item.
  2. Tira os valores fora da curva (muito baratos ou muito caros).
  3. Calcula mediana, média, mínimo e máximo.
  4. Compara com os orçamentos da demanda e com o preço estimado e avisa:
       SOBREPRECO: estimativa bem acima do que o governo paga  -> pagar caro.
       RISCO_DESERTA: estimativa bem abaixo do mercado público -> ninguém oferta.
"""
from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from datetime import date, datetime

FONTES_PROIBIDAS = ("shopee", "mercadolivre", "mercado livre", "aliexpress", "shein", "temu", "olx")


@dataclass
class Estatistica:
    n: int
    n_descartados: int
    mediana: float | None
    media: float | None
    minimo: float | None
    maximo: float | None
    unidades: dict[str, int] = field(default_factory=dict)
    amostra: list[dict] = field(default_factory=list)


def _data(txt) -> date | None:
    if not txt:
        return None
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y"):
        try:
            return datetime.strptime(str(txt)[:19], fmt).date()
        except ValueError:
            continue
    return None


def filtrar_outliers(valores: list[float], fator: float = 1.5) -> tuple[list[float], list[float]]:
    """Regra do intervalo interquartil (IQR): descarta o que está muito longe do meio."""
    if len(valores) < 4:
        return valores, []
    q = statistics.quantiles(valores, n=4)
    q1, q3 = q[0], q[2]
    iqr = q3 - q1
    lo, hi = q1 - fator * iqr, q3 + fator * iqr
    bons = [v for v in valores if lo <= v <= hi]
    return bons, [v for v in valores if v < lo or v > hi]


def estatisticas(registros: list[dict], *, meses: int = 12, unidade: str | None = None,
                 hoje: date | None = None) -> Estatistica:
    """Resume os registros de preço da API (campo precoUnitario)."""
    hoje = hoje or date.today()
    unidades: dict[str, int] = {}
    usados = []
    for r in registros:
        u = (r.get("siglaUnidadeFornecimento") or r.get("nomeUnidadeFornecimento") or "").upper()
        unidades[u] = unidades.get(u, 0) + 1
        d = _data(r.get("dataResultado") or r.get("dataCompra"))
        if d and (hoje - d).days > meses * 31:
            continue
        if unidade and u and unidade.upper()[:2] != u[:2]:
            continue
        try:
            p = float(r.get("precoUnitario"))
        except (TypeError, ValueError):
            continue
        if p > 0:
            usados.append((p, r))
    valores = [p for p, _ in usados]
    bons, fora = filtrar_outliers(valores)
    if not bons:
        return Estatistica(0, len(fora), None, None, None, None, unidades)
    amostra = sorted((r for p, r in usados if p in bons), key=lambda r: str(r.get("dataResultado") or ""), reverse=True)[:10]
    return Estatistica(
        n=len(bons), n_descartados=len(fora), mediana=round(statistics.median(bons), 2),
        media=round(statistics.fmean(bons), 2), minimo=round(min(bons), 2), maximo=round(max(bons), 2),
        unidades=unidades, amostra=amostra,
    )


@dataclass
class Alerta:
    tipo: str  # OK | SOBREPRECO | RISCO_DESERTA | FONTE_PROIBIDA | POUCOS_ORCAMENTOS | ORCAMENTO_VELHO | SEM_REFERENCIA
    detalhe: str

    def __str__(self) -> str:
        return f"[{self.tipo}] {self.detalhe}"


def avaliar(preco_estimado: float | None, est: Estatistica | None, orcamentos: list | None = None, *,
            limite_sobrepreco: float = 0.5, limite_deserta: float = 0.3, validade_dias: int = 180,
            hoje: date | None = None) -> list[Alerta]:
    """Compara a estimativa com a referência pública e confere os orçamentos.

    limite_sobrepreco=0.5 -> alerta se a estimativa passar 50% acima da mediana pública.
    limite_deserta=0.3    -> alerta se a estimativa ficar 30% abaixo da mediana pública.
    """
    hoje = hoje or date.today()
    alertas: list[Alerta] = []
    orcamentos = orcamentos or []
    if len(orcamentos) < 3:
        alertas.append(Alerta("POUCOS_ORCAMENTOS", f"{len(orcamentos)} orçamento(s); o padrão do PME é 3, com frete."))
    for o in orcamentos:
        nome = (getattr(o, "fornecedor", "") + " " + (getattr(o, "link", None) or "")).lower()
        if any(f in nome for f in FONTES_PROIBIDAS):
            alertas.append(Alerta("FONTE_PROIBIDA", f"'{o.fornecedor}' é marketplace; não vale como orçamento."))
        d = _data(getattr(o, "data", None))
        if d and (hoje - d).days > validade_dias:
            alertas.append(Alerta("ORCAMENTO_VELHO", f"orçamento de {o.fornecedor} tem {(hoje - d).days} dias."))
    if est is None or est.mediana is None:
        alertas.append(Alerta("SEM_REFERENCIA", "sem preços públicos para comparar; use PNCP/painel de preços manualmente."))
        return alertas
    if preco_estimado is None:
        alertas.append(Alerta("SEM_REFERENCIA", f"sem preço estimado. Referência pública: mediana R$ {est.mediana:.2f} (n={est.n})."))
        return alertas
    razao = preco_estimado / est.mediana
    if razao > 1 + limite_sobrepreco:
        alertas.append(Alerta("SOBREPRECO", f"estimativa R$ {preco_estimado:.2f} está {100 * (razao - 1):.0f}% acima da mediana "
                                            f"pública R$ {est.mediana:.2f} (n={est.n}). Confira se a especificação é a mesma."))
    elif razao < 1 - limite_deserta:
        alertas.append(Alerta("RISCO_DESERTA", f"estimativa R$ {preco_estimado:.2f} está {100 * (1 - razao):.0f}% abaixo da mediana "
                                               f"pública R$ {est.mediana:.2f} (n={est.n}). Fornecedores podem não ofertar."))
    else:
        alertas.append(Alerta("OK", f"estimativa R$ {preco_estimado:.2f} compatível com a mediana pública R$ {est.mediana:.2f} (n={est.n})."))
    return alertas
