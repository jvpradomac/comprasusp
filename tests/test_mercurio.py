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
