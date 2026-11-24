from datetime import date

from comprasusp.modelo import Orcamento
from comprasusp.precos.memorial import Politica, estimar_item, gerar_memorial
from comprasusp.precos.pesquisa import avaliar, estatisticas

HOJE = date(2026, 11, 24)


def regs(valores, data="2026-06-01"):
    return [{"precoUnitario": v, "dataResultado": data, "siglaUnidadeFornecimento": "UN"} for v in valores]


def test_estatisticas_descarta_fora_da_curva_e_antigos():
    e = estatisticas(regs([10, 11, 12, 12.5, 13, 100]) + regs([1], "2020-01-01"), hoje=HOJE)
    assert e.n == 5 and e.n_descartados == 1 and e.mediana == 12.0


def test_alertas():
    e = estatisticas(regs([10, 11, 12, 13, 14]), hoje=HOJE)
    tipos = lambda p: {a.tipo for a in avaliar(p, e, [], hoje=HOJE)}
    assert "RISCO_DESERTA" in tipos(6)
    assert "SOBREPRECO" in tipos(30)
    assert "OK" in tipos(12.5)


def test_marketplace_e_orcamento_velho():
    orc = [Orcamento("Loja no Mercado Livre", 10, data="2026-11-01"), Orcamento("X", 10, data="2025-01-01"),
           Orcamento("Y", 10, data="2026-11-01")]
    tipos = {a.tipo for a in avaliar(10, None, orc, hoje=HOJE)}
    assert {"FONTE_PROIBIDA", "ORCAMENTO_VELHO", "SEM_REFERENCIA"} <= tipos


def test_memorial_frete_e_margem(demanda):
    it = demanda.itens[0]
    # A: 22,90 + 25/48 = 23,42 ; B: 24,50 ; C (varejo): (18,90 + 15/48) * 1,3 = 24,98 -> média 24,30
    assert estimar_item(it) == 24.30
    assert estimar_item(it, Politica(criterio="mediana")) == 24.50
    assert estimar_item(it, Politica(criterio="menor")) == 23.42
    txt = gerar_memorial(demanda)
    assert "R$ 1.166,40" in txt and demanda.valor_total == 1166.4
