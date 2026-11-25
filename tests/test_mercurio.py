import os
from pathlib import Path

import pytest

from comprasusp.mercurio.robo import BotaoProibido, Passo, executar, montar_passos
from comprasusp.precos.memorial import gerar_memorial
from conftest import FIX

SEL = {
    "textos_proibidos": ["encaminhar", "enviar"],
    "folha_rosto": {"campos": {"finalidade": "label=Finalidade"}},
    "itens": {"campos": {"cod_mat": "#codmat"}},
    "etp": {"aba": "#aba-etp", "campos": {"I": "textarea[name='inciso1']", "VI": "textarea[name='inciso6']"},
            "botao_salvar": "#salvar"},
}


def test_montar_passos_sem_navegador(demanda):
    gerar_memorial(demanda)
    passos = montar_passos(demanda, SEL)
    nomes = [(p.grupo, p.campo) for p in passos]
    assert ("folha_rosto", "finalidade") in nomes and ("etp", "inciso VI") in nomes
    sem_seletor = [p for p in passos if not p.seletor]
    assert any(p.campo == "inciso II" for p in sem_seletor)  # TODO -> fica para colar à mão


@pytest.fixture
def pagina():
    sync = pytest.importorskip("playwright.sync_api")
    exe = os.environ.get("COMPRASUSP_CHROMIUM") or ("/opt/pw-browsers/chromium" if Path("/opt/pw-browsers/chromium").exists() else None)
    with sync.sync_playwright() as pw:
        try:
            nav = pw.chromium.launch(headless=True, executable_path=exe) if exe else pw.chromium.launch(headless=True)
        except Exception as e:
            pytest.skip(f"Chromium indisponível: {e}")
        page = nav.new_page()
        page.goto((FIX / "mercurio_falso.html").as_uri())
        yield page
        nav.close()


def test_robo_preenche_pagina_falsa(demanda, pagina):
    gerar_memorial(demanda)
    res = executar(pagina, montar_passos(demanda, SEL), SEL)
    assert "Laboratório de Medições" in pagina.locator("#finalidade").input_value()
    assert pagina.locator("#codmat").input_value() == "327786"
    assert "R$ 1.166,40" in pagina.locator("textarea[name='inciso6']").input_value()
    assert pagina.evaluate("window.salvo") is True
    assert any("inciso II" in n for n, _ in res.manuais)


def test_robo_nunca_encaminha(pagina):
    with pytest.raises(BotaoProibido):
        executar(pagina, [Passo("x", "botão", "#encaminhar", "", "clique")], SEL)
    assert pagina.evaluate("window.encaminhado") is None


def test_pessoa_pode_pular(demanda, pagina):
    res = executar(pagina, [Passo("item 1", "cod_mat", "#codmat", "123")], SEL, perguntar=lambda p: "n")
    assert res.pulados == ["item 1 / cod_mat"] and pagina.locator("#codmat").input_value() == ""


# ---------------------------------------------------------------------------
# Telas no formato do documento do PME (abas Demanda/Itens/ETP/TRP, rótulos em tabela)
from comprasusp.mercurio.robo import carregar_seletores


@pytest.fixture
def telas():
    sync = pytest.importorskip("playwright.sync_api")
    exe = os.environ.get("COMPRASUSP_CHROMIUM") or ("/opt/pw-browsers/chromium" if Path("/opt/pw-browsers/chromium").exists() else None)
    with sync.sync_playwright() as pw:
        try:
            nav = pw.chromium.launch(headless=True, executable_path=exe) if exe else pw.chromium.launch(headless=True)
        except Exception as e:
            pytest.skip(f"Chromium indisponível: {e}")
        page = nav.new_page()
        page.goto((FIX / "mercurio_telas.html").as_uri())
        yield page
        nav.close()


def test_seletores_reais_preenchem_as_abas(demanda, telas, tmp_path):
    gerar_memorial(demanda)
    sel = carregar_seletores()
    pdf = tmp_path / "TRP.pdf"
    pdf.write_bytes(b"%PDF-1.4 teste")
    passos = montar_passos(demanda, sel, trp_pdf=str(pdf), anexo_vi_pdf=str(pdf))
    # a sub-tela do item abre quando a pessoa clica no item; aqui o teste clica por ela
    for p in passos:
        if p.tipo == "espera":
            p.tipo, p.seletor = "clique", "text=1 - PILHA"
    res = executar(telas, passos, sel)
    v = lambda css: telas.locator(css).input_value()
    assert v("#ud") == "3 - EP" and "PME" in v("#cd")
    assert "DFD 9999/2025" in v("#pncp")
    assert "Laboratório de Medições" in v("#finalidade")
    assert v("#catmat") == "368173" and v("#qtd") == "48" and v("#catel") == "Sim"
    assert "9 V" in v("#espec")
    assert v("#etpI") != "" and "R$" in v("#etpVI")
    assert v("#obs") == "Em anexo."
    assert telas.evaluate("document.getElementById('arqtrp').files.length") == 1
    assert telas.evaluate("document.getElementById('arqVI').files.length") == 1
    assert telas.evaluate("window.salvoDemanda && window.salvoItem && window.salvoEtp && window.salvoTrp") is True
    # códigos de material/bem ficam cinza no Mercúrio: viram tarefa manual com a dica do botão "..."
    manuais = dict(res.manuais)
    assert "item 1 / cod_mat" in manuais and "..." in manuais["item 1 / cod_mat"]
    assert telas.evaluate("window.encaminhado") is None


def test_etp_cada_inciso_no_seu_campo(demanda, telas):
    sel = carregar_seletores()
    demanda.textos["etp"] = {k: f"texto do inciso {k}" for k in
                             ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII"]}
    passos = [p for p in montar_passos(demanda, sel) if p.grupo == "etp"]
    executar(telas, passos, sel)
    for k in ["I", "II", "V", "VI", "IX", "X", "XI", "XII", "XIII"]:
        assert telas.locator(f"#etp{k}").input_value().startswith(f"texto do inciso {k}"), k
