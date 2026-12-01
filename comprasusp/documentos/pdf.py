"""PDFs prontos para anexar no Mercúrio, sem abrir o Word.

- TRP.pdf: vai na aba TRP.
- ETP.pdf e ARP.pdf: para revisar e arquivar (no Mercúrio o texto vai nos campos).
- anexo-VI.pdf: tabela-resumo dos orçamentos + os PDFs dos orçamentos dos fornecedores
  (campo `arquivo` de cada orçamento no YAML), num arquivo só, como o PME anexa no inciso VI.

O PDF sai do próprio navegador (Edge/Chrome) pelo Playwright, que o projeto já usa
no robô. Não precisa de Word, LibreOffice nem internet.
"""
from __future__ import annotations

import html
from pathlib import Path

from comprasusp.modelo import Demanda
from comprasusp.precos.memorial import Politica, brl, estimar_item, preco_ajustado

CSS = """
@page { size: A4; margin: 18mm 16mm; }
body { font-family: Arial, Helvetica, sans-serif; font-size: 10.5pt; line-height: 1.4; color: #000; }
.topo { font-size: 9pt; text-align: center; border-bottom: 1px solid #000; padding-bottom: 4px; margin-bottom: 10px; }
h1 { font-size: 13pt; text-align: center; margin: 6px 0 2px; }
.sub { text-align: center; margin-bottom: 12px; }
h2 { font-size: 10.5pt; margin: 12px 0 3px; }
p { margin: 0 0 5px; white-space: pre-wrap; }
table { border-collapse: collapse; width: 100%; font-size: 9pt; margin: 6px 0 10px; }
th, td { border: 1px solid #666; padding: 3px 5px; vertical-align: top; }
th { background: #e6e6e6; }
td.n { text-align: right; white-space: nowrap; }
.rodape { margin-top: 18px; font-size: 8.5pt; font-style: italic; color: #444; }
.caixa { font-family: "Segoe UI Symbol", Arial, sans-serif; }
"""
TOPO = "UNIVERSIDADE DE SÃO PAULO · ESCOLA POLITÉCNICA · DEPARTAMENTO DE ENGENHARIA MECÂNICA"
RODAPE = "Rascunho gerado pelo comprasusp. Revisar antes de anexar e assinar no USPAssina."


def _e(v) -> str:
    return html.escape(str(v if v not in (None, "") else "PENDENTE"))


def _data(v) -> str:
    """AAAA-MM-DD -> DD/MM/AAAA (o resto passa igual)."""
    v = str(v or "—")
    return f"{v[8:10]}/{v[5:7]}/{v[:4]}" if len(v) == 10 and v[4] == "-" and v[7] == "-" else v


def _pagina(titulo: str, subtitulo: str, corpo: str) -> str:
    return (f"<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><style>{CSS}</style></head><body>"
            f"<div class='topo'>{TOPO}</div><h1>{_e(titulo)}</h1><div class='sub'>{_e(subtitulo)}</div>"
            f"{corpo}<div class='rodape'>{RODAPE}</div></body></html>")


def html_trp(d: Demanda, t: dict, campos: dict, endereco: str) -> str:
    trp = t["trp"]
    tipo = trp.get("tipo_bem", "")
    marca = lambda nome: "☒" if tipo == nome else "☐"  # noqa: E731
    corpo = [f"<p><span class='caixa'>{marca('Bem de Consumo')}</span> Bem de Consumo; "
             f"<span class='caixa'>{marca('Bem Permanente')}</span> Bem Permanente"
             + ("" if tipo in ("Bem de Consumo", "Bem Permanente") else f" &nbsp;({_e(tipo)})") + "</p>"]
    if d.responsaveis_recebimento:
        resp = "; ".join(f"{r.get('nome')} ({r.get('telefone') or r.get('ramal') or 's/ telefone'})"
                         for r in d.responsaveis_recebimento)
        corpo.append(f"<p><b>Responsáveis pelo recebimento:</b> {_e(resp)}</p>")
    corpo.append(f"<p><b>Local de entrega:</b> {_e(endereco)}</p>")
    for r in d.responsaveis_uso or []:
        corpo.append(f"<p><b>Nome:</b> {_e(r.get('nome'))} &nbsp; <b>nº USP:</b> {_e(r.get('numero_usp'))} "
                     f"&nbsp; <b>Local:</b> {_e(r.get('local') or d.local_uso)}</p>")
    for k, nome in campos.items():
        corpo.append(f"<h2>{k}. {_e(nome)}</h2><p>{_e(trp.get(k))}</p>")
    return _pagina("Termo de Referência Preliminar (TRP) - Fornecimento", f"Demanda {d.numero or '(nova)'}",
                   "".join(corpo))


def html_etp(d: Demanda, t: dict, titulos: dict, incisos) -> str:
    corpo = "".join(f"<h2>{k} - {_e(titulos[k])}</h2><p>{_e(t['etp'].get(k))}</p>" for k in incisos)
    return _pagina("Estudo Técnico Preliminar", f"Demanda de compra nº {d.numero or '(nova)'}", corpo)


def html_arp(d: Demanda, t: dict) -> str:
    linhas = "".join(
        f"<tr><td>{_e(r.get('risco'))}</td><td class='n'>{_e(r.get('probabilidade'))}</td>"
        f"<td class='n'>{_e(r.get('impacto'))}</td><td class='n'>{_e(r.get('mitigacao'))}</td>"
        f"<td>{_e(r.get('solucao'))}</td></tr>" for r in t.get("arp") or [])
    corpo = ("<table><tr><th>Tipo de risco</th><th>Probabilidade</th><th>Impacto</th><th>Mitigação</th>"
             f"<th>Soluções</th></tr>{linhas or '<tr><td colspan=5>PENDENTE</td></tr>'}</table>")
    return _pagina("Análise de Risco Preliminar", f"Demanda {d.numero or '(nova)'}", corpo)


def html_anexo_vi(d: Demanda, politica: Politica | None = None) -> str:
    politica = politica or Politica()
    blocos = []
    for n, item in enumerate(d.itens, 1):
        linhas = "".join(
            f"<tr><td>{_e(o.fornecedor)}</td><td>{_e(o.produto or item.descricao)}</td><td style='white-space:nowrap'>{_e(_data(o.data))}</td>"
            f"<td class='n'>{brl(o.preco_unitario)}</td><td class='n'>{item.quantidade:g}</td>"
            f"<td class='n'>{brl(o.preco_unitario * item.quantidade)}</td><td class='n'>{brl(o.frete or 0)}</td>"
            f"<td class='n'>{brl(o.preco_unitario * item.quantidade + (o.frete or 0))}</td>"
            f"<td class='n'>{brl(preco_ajustado(o, item.quantidade, politica))}</td></tr>" for o in item.orcamentos)
        est = estimar_item(item, politica)
        total = round(est * item.quantidade, 2) if est is not None else None
        blocos.append(
            f"<h2>Item {n}: {_e(item.descricao)} ({item.quantidade:g} {_e(item.unidade)})</h2>"
            "<table><tr><th>Fornecedor</th><th>Material / serviço</th><th>Data</th><th>Valor unitário</th>"
            "<th>Qtd.</th><th>Valor total</th><th>Frete</th><th>Total + frete</th><th>Unitário ajustado</th></tr>"
            f"{linhas or '<tr><td colspan=9>Sem orçamentos no YAML</td></tr>'}</table>"
            f"<p><b>Média unitária:</b> {brl(est)} &nbsp; <b>Média total:</b> {brl(total)}</p>")
    criterio = ("Critério: média dos orçamentos com frete rateado pela quantidade"
                + (f"; orçamentos de varejo acrescidos de {politica.margem_varejo:.0%}" if any(
                    o.fonte == "varejo" for i in d.itens for o in i.orcamentos) else "") + ".")
    corpo = (f"<p>{_e(criterio)}</p>" + "".join(blocos)
             + f"<h2>VALOR TOTAL ESTIMADO DA CONTRATAÇÃO: {brl(d.valor_total)}</h2>")
    return _pagina("Inciso VI · Estimativa do valor da contratação", f"Demanda {d.numero or '(nova)'}", corpo)


def html_para_pdf(paginas: dict[Path, str]) -> list[Path]:
    """Imprime várias páginas HTML em PDF numa única abertura do navegador."""
    from playwright.sync_api import sync_playwright

    from comprasusp.navegador import lancar

    feitos = []
    with sync_playwright() as pw:
        nav = lancar(pw.chromium, headless=True)
        try:
            page = nav.new_page()
            for destino, conteudo in paginas.items():
                page.set_content(conteudo, wait_until="load")
                page.pdf(path=str(destino), format="A4", print_background=True)
                feitos.append(Path(destino))
        finally:
            nav.close()
    return feitos


def juntar_pdfs(partes: list[Path], destino: Path) -> tuple[Path, list[str]]:
    """Junta PDFs na ordem dada. Devolve o arquivo e a lista de anexos que não existiam."""
    from pypdf import PdfWriter

    faltando = []
    w = PdfWriter()
    for p in partes:
        p = Path(p)
        if not p.exists():
            faltando.append(str(p))
            continue
        w.append(str(p))
    with open(destino, "wb") as f:
        w.write(f)
    return Path(destino), faltando
