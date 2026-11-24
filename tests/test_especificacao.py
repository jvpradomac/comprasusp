from comprasusp.especificacao.verificador import resumo, verificar


def niveis(aps):
    return {a.nivel for a in aps}


def test_marca_e_vago():
    aps = verificar("Paquímetro digital Mitutoyo de boa qualidade")
    assert "RESTRITIVO" in niveis(aps) and "GENERICO" in niveis(aps)
    assert "vaga e restritiva" in resumo(aps)


def test_medidas_exatas_viram_restritivo():
    aps = verificar("Bateria recarregável", ["tensão 8,7 V", "capacidade 2600 mAh"])
    assert any(a.nivel == "RESTRITIVO" and "tolerância" in a.motivo for a in aps)


def test_descricao_boa_passa():
    aps = verificar("Bateria recarregável Ni-MH 9 V", ["tensão nominal mínima de 8,4 V", "capacidade mínima de 250 mAh",
                                                       "conforme CONAMA 401/2008"], tipo_bem="consumo")
    assert "RESTRITIVO" not in niveis(aps) and "GENERICO" not in niveis(aps)


def test_garantia_so_para_permanente():
    assert any(a.trecho == "garantia" for a in verificar("Bancada de aço 1500 mm mínimo, norma NBR 13961", tipo_bem="permanente"))
    assert not any(a.trecho == "garantia" for a in verificar("Pilha alcalina AA 1,5 V mínimo", tipo_bem="consumo"))


def test_tolerancia_com_simbolo():
    aps = verificar("Bloco de aço", ["comprimento 100 mm ± 2 mm", "largura 50 mm +/- 1 mm"])
    assert not any("tolerância" in a.motivo for a in aps)
