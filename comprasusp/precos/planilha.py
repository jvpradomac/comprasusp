"""Planilha de orçamentos no formato que o PME já usa (anexo do inciso VI do ETP).

Colunas, iguais às planilhas do Drive ("Demanda 21840_2026 - ... - Orçamentos Resumo.xlsx"):
FORNECEDORES | MATERIAL / SERVIÇO | VALOR UNITÁRIO | QUANTIDADE | VALOR TOTAL | FRETE |
VL. TOTAL + FRETE | MÉDIA UNITÁRIA | MÉDIA TOTAL, e no fim
"VALOR TOTAL ESTIMADO DA CONTRATAÇÃO".

As contas ficam como fórmulas do Excel, para quem abrir conferir e mexer.
A média unitária usa o preço ajustado do memorial (frete rateado e margem de
varejo), então bate com o preço que vai para o Mercúrio.
"""
from __future__ import annotations

from pathlib import Path

from comprasusp.modelo import Demanda
from comprasusp.precos.memorial import Politica, estimar_item

CABECALHO = ["FORNECEDORES", "MATERIAL / SERVIÇO", "VALOR UNITÁRIO", "QUANTIDADE", "VALOR TOTAL", "FRETE",
             "VL. TOTAL + FRETE", "MÉDIA UNITÁRIA", "MÉDIA TOTAL"]
FORMATO_BRL = '"R$" #,##0.00'


def gerar_planilha(d: Demanda, caminho: str | Path, politica: Politica | None = None) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    politica = politica or Politica()
    wb = Workbook()
    ws = wb.active
    ws.title = "Orçamentos"
    fino = Side(style="thin", color="999999")
    borda = Border(left=fino, right=fino, top=fino, bottom=fino)
    ws.append(CABECALHO)
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="D9E1F2")
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = borda

    linhas_media_total = []
    for item in d.itens:
        if not item.orcamentos:
            continue
        inicio = ws.max_row + 1
        est = estimar_item(item, politica)
        for o in item.orcamentos:
            nome = o.produto and f"{item.descricao} ({o.produto})" or item.descricao
            r = ws.max_row + 1
            ws.append([o.fornecedor, nome, o.preco_unitario, item.quantidade, f"=C{r}*D{r}", o.frete or 0,
                       f"=E{r}+F{r}"])
        fim = ws.max_row
        # Média do item na primeira linha do bloco (como nas planilhas do PME)
        ws.cell(inicio, 8, est)
        ws.cell(inicio, 9, f"=H{inicio}*D{inicio}")
        linhas_media_total.append(inicio)
        if fim > inicio:
            ws.merge_cells(start_row=inicio, start_column=8, end_row=fim, end_column=8)
            ws.merge_cells(start_row=inicio, start_column=9, end_row=fim, end_column=9)

    r = ws.max_row + 2
    ws.cell(r, 1, "VALOR TOTAL ESTIMADO DA CONTRATAÇÃO:").font = Font(bold=True)
    ws.cell(r, 9, "=" + "+".join(f"I{x}" for x in linhas_media_total) if linhas_media_total else 0).font = Font(bold=True)
    ws.cell(r + 2, 1, "Média unitária: média dos orçamentos com frete rateado"
                      + (f"; orçamentos de varejo com +{politica.margem_varejo:.0%}." if any(
                          o.fonte == "varejo" for i in d.itens for o in i.orcamentos) else "."))

    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        for c in row:
            if c.column in (3, 5, 6, 7, 8, 9):
                c.number_format = FORMATO_BRL
            if c.row < r:
                c.border = borda
                c.alignment = Alignment(vertical="center", wrap_text=c.column == 2)
    for col, larg in zip("ABCDEFGHI", (38, 48, 15, 12, 15, 12, 17, 16, 16)):
        ws.column_dimensions[col].width = larg
    caminho = Path(caminho)
    wb.save(caminho)
    return caminho
