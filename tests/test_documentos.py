from comprasusp.documentos.checagem import checar
from comprasusp.documentos.gerar import completar_textos, gerar_pacote
from comprasusp.precos.memorial import gerar_memorial


def status(demanda, catalogo):
    gerar_memorial(demanda)
    demanda.textos = completar_textos(demanda)
    return {l.n: l.status for l in checar(demanda, catalogo=catalogo)}


def test_exemplo_passa(demanda, catalogo):
    s = status(demanda, catalogo)
    assert s[2] == s[3] == s[5] == s[6] == s[8] == s[11] == s[12] == s[13] == "OK", s


def test_pega_erros_reais_dos_dossies(demanda, catalogo):
    # 131530: ETP com R$ 1.600,00 e demanda com outro valor; extenso errado; marketplace
    demanda.textos["etp"]["VI"] = "O valor total estimado é de R$ 1.600,00 (mil e seiscentos reais)."
    demanda.valor_total_mercurio = 1469.00
    demanda.itens[0].orcamentos[2].fornecedor = "Shopee"
    demanda.textos["etp"]["IV"] = ""
    s = status(demanda, catalogo)
    assert s[2] == "ALERTA" and s[3] == "ALERTA" and s[11] == "FALTA" and s[13] == "FALTA"


def test_tipo_bem_do_trp_vem_dos_itens(demanda):
    gerar_memorial(demanda)
    t = completar_textos(demanda)
    assert t["trp"]["tipo_bem"] == "Bem de Consumo"
    assert t["trp"]["4"] == "Item 1: 48"
    assert "mil cento e sessenta e seis reais e quarenta centavos" in t["etp"]["VI"]


def test_gera_arquivos(demanda, catalogo, tmp_path):
    arqs = gerar_pacote(demanda, tmp_path, catalogo=catalogo)
    for k in ("etp", "trp", "arp", "memorial", "checagem", "pacote"):
        assert arqs[k].exists() and arqs[k].stat().st_size > 0
    from docx import Document

    texto = "\n".join(p.text for p in Document(str(arqs["trp"])).paragraphs)
    assert "Bem de Consumo" in texto and "Capacidade mínima de 500 mAh" in texto
