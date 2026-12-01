"""Fluxo completo: planilha no formato do PME, PDFs e comando `pacote`."""
from pathlib import Path

import pytest

from comprasusp.cli import main
from comprasusp.documentos.pdf import _data, html_anexo_vi, juntar_pdfs
from comprasusp.precos.memorial import gerar_memorial
from comprasusp.precos.planilha import CABECALHO, gerar_planilha

RAIZ = Path(__file__).resolve().parents[1]


def test_planilha_no_formato_do_pme(demanda, tmp_path):
    gerar_memorial(demanda)
    arq = gerar_planilha(demanda, tmp_path / "orc.xlsx")
    import openpyxl

    ws = openpyxl.load_workbook(arq).active
    assert [c.value for c in ws[1]] == CABECALHO
    assert ws["C2"].value == 22.9 and ws["E2"].value == "=C2*D2" and ws["G2"].value == "=E2+F2"
    assert ws["H2"].value == pytest.approx(24.30)  # mesma média do memorial e do Mercúrio
    total = [r for r in ws.iter_rows() if r[0].value and "VALOR TOTAL ESTIMADO" in str(r[0].value)][0]
    assert total[8].value == "=I2"


def test_anexo_vi_tem_total_e_datas_brasileiras(demanda):
    gerar_memorial(demanda)
    h = html_anexo_vi(demanda)
    assert "R$ 1.166,40" in h and "10/11/2026" in h
    assert _data("2026-01-05") == "05/01/2026" and _data(None) == "—"


def test_juntar_pdfs_avisa_orcamento_faltando(tmp_path):
    from pypdf import PdfWriter

    a = tmp_path / "a.pdf"
    w = PdfWriter()
    w.add_blank_page(100, 100)
    w.write(str(a))
    saida, faltando = juntar_pdfs([a, a, tmp_path / "nao-existe.pdf"], tmp_path / "junto.pdf")
    from pypdf import PdfReader

    assert len(PdfReader(str(saida)).pages) == 2 and faltando == [str(tmp_path / "nao-existe.pdf")]


def _tem_navegador() -> bool:
    try:
        from playwright.sync_api import sync_playwright

        from comprasusp.navegador import lancar

        with sync_playwright() as pw:
            lancar(pw.chromium, headless=True).close()
        return True
    except Exception:
        return False


def test_pacote_completo_gera_pdfs(tmp_path, capsys):
    if not _tem_navegador():
        pytest.skip("sem navegador para imprimir PDF")
    main(["pacote", str(RAIZ / "exemplos" / "demanda-exemplo.yaml"), "--saida", str(tmp_path)])
    out = capsys.readouterr().out
    pasta = tmp_path / "demanda-exemplo"
    for nome in ("TRP.pdf", "ETP.pdf", "ARP.pdf", "anexo-VI.pdf", "orcamentos.xlsx", "checagem.md", "TRP.docx"):
        assert (pasta / nome).exists(), nome
    assert "5/5 Mercúrio" in out and "FALTA" not in out.split("Checagem:")[1].splitlines()[0]
    # o robô acha os PDFs gerados sozinho
    main(["mercurio", "preencher", str(RAIZ / "exemplos" / "demanda-exemplo.yaml"), "--simular", "--saida", str(tmp_path)])
    out = capsys.readouterr().out
    assert "TRP.pdf" in out and "anexo-VI.pdf" in out and "trp / anexo PDF" in out
