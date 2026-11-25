"""Cada teste reproduz um caso real que deu errado em 2026 (dados de catálogo e preços dos dossiês)."""
from comprasusp import riscos
from comprasusp.modelo import Codigos, Demanda, Item, Orcamento


def demanda(*itens, etp=None, tipo="Compra"):
    return Demanda(finalidade="teste", necessidade="teste", verba="Orçamento PME", itens=list(itens), tipo=tipo,
                   textos={"etp": etp or {}})


def regras(d):
    return {r.regra for r in riscos.avaliar(d, catalogo=[])}


def test_60560_suporte_parede_com_codigo_de_pedestal():
    cat = ("EQUIPAMENTOS FOTOGRAFICOS / ACESSORIOS DE EQUIPAMENTOS DE PROJECAO / SUPORTE PARA TELEVISOR | "
           "MATERIAL: ACO; 4 RODIZIOS GIRATORIOS, SENDO 2 COM FREIO; SUPORTE TIPO PEDESTAL DE CHAO; PARA 02 TVS")
    it = Item("Suporte de parede articulado para televisor de 23 a 75 polegadas", 1, tipo_bem="permanente",
              codigos=Codigos(cod_bem=10132643, item_despesa="44905234", descricao_catalogo=cat))
    rs = riscos.avaliar(demanda(it), catalogo=[])
    assert any(r.regra == "CODIGO_X_PEDIDO" and r.nivel == "ALTO" and "montagem" in r.detalhe for r in rs)


def test_168_barometro_de_mercurio_com_codigo_digital():
    cat = "EQUIPAMENTO USO LABORATORIAL | MEDIDOR DIGITAL DE UMIDADE; TEMPERATURA E PRESSAO ATMOSFERICAS; ALIMENTADO POR PILHAS"
    it = Item("Barômetro de Torricelli de coluna de mercúrio, faixa 630 a 800 mmHg", 1, tipo_bem="permanente",
              codigos=Codigos(cod_bem=9989200, item_despesa="44905235", descricao_catalogo=cat))
    assert {"CODIGO_X_PEDIDO", "PRODUTO_CONTROLADO"} <= regras(demanda(it))


def test_14525_forno_de_fusao_com_codigo_de_mufla():
    cat = "EQUIPAMENTOS DE USO LABORATORIAL / FORNO DE MUFLA | TEMPERATURA DE 300 A 1200 GRAUS CELSIUS"
    it = Item("Forno elétrico portátil para fusão de metais não ferrosos", 1, tipo_bem="permanente",
              codigos=Codigos(cod_bem=9531068, item_despesa="44905235", descricao_catalogo=cat))
    assert "CODIGO_X_PEDIDO" in regras(demanda(it))


def test_84833_chave_de_partida_preco_baixo_e_potencia_diferente():
    cat = "CHAVES ELETRICAS E INTERRUPTORES / CHAVE DE PARTIDA | TIPO PARTIDA DIRETA; CAPACIDADE DE COMUTACAO 4CV; 220V; 12A"
    it = Item("Chave de partida direta, alimentação 220 V, potência de 2 CV", 7, tipo_bem="permanente",
              codigos=Codigos(cod_bem=9693874, item_despesa="33903054", descricao_catalogo=cat),
              orcamentos=[Orcamento("A", 212.44, 15.34), Orcamento("B", 565.25), Orcamento("C", 450.10, 15.0)])
    rs = riscos.avaliar(demanda(it), catalogo=[])
    nomes = {r.regra for r in rs}
    assert {"NUMERO_X_CODIGO", "PRECO_DISPERSO", "TIPO_BEM"} <= nomes
    assert any("abaixo dos demais" in r.detalhe for r in rs)


def test_262154_refeita_com_precos_coerentes_nao_acusa_preco():
    it = Item("Chave de partida direta 2 CV", 7, tipo_bem="consumo", codigos=Codigos(item_despesa="33903054"),
              orcamentos=[Orcamento("A", 617.46, 68.99), Orcamento("B", 448.66, 25.80), Orcamento("C", 491.26)])
    assert "PRECO_DISPERSO" not in regras(demanda(it))


def test_70913_produtos_diferentes_e_copia_e_cola():
    it = Item("Impressora multifuncional com tanque de tinta", 1, tipo_bem="permanente",
              codigos=Codigos(item_despesa="44905220"),
              orcamentos=[Orcamento("A", 4409.10, produto="Epson L14150"), Orcamento("B", 2182.00, produto="Epson L5590"),
                          Orcamento("C", 1892.30, produto="Canon G7010")])
    d = demanda(it, etp={"VIII": "Não há contratações interdependentes, sendo o monitor elemento acessório."})
    assert {"PRODUTOS_DIFERENTES", "PRECO_DISPERSO", "COPIA_E_COLA"} <= regras(d)


def test_61639_mouse_gamer_e_luxo():
    it = Item("Mouse gamer com iluminação RGB", 1, codigos=Codigos(item_despesa="33903061"))
    assert "LUXO" in regras(demanda(it))


def test_131386_querosene_e_cupinicida():
    d = demanda(Item("Querosene", 20, codigos=Codigos(item_despesa="33903022")),
                Item("Cupinicida líquido", 4, codigos=Codigos(item_despesa="33903014")))
    assert "PRODUTO_CONTROLADO" in regras(d)


def test_pilha_sem_mercurio_nao_e_controlado():
    it = Item("Pilha alcalina 9 V", 48, requisitos=["sem mercúrio e cádmio acima do limite"],
              codigos=Codigos(item_despesa="33903050"))
    assert "PRODUTO_CONTROLADO" not in regras(demanda(it))


def test_96610_itens_de_poucos_reais():
    it = Item("Folha de lixa para madeira, grão 80", 50, codigos=Codigos(item_despesa="33903052"), preco_estimado=1.42)
    assert "BAIXO_VALOR" in regras(demanda(it))
    assert "BAIXO_VALOR" not in regras(demanda(it, tipo="Adiantamento"))
