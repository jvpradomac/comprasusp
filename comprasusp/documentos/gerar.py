"""Gera os documentos da demanda (ETP, TRP, ARP e memorial) em Word e markdown.

Como funciona:
  - Os TEXTOS (incisos do ETP, campos do TRP, riscos da ARP) ficam no YAML da
    demanda, em `textos:`. Quem redige é o Claude seguindo `instrucoes/*.md`,
    e a pessoa revisa.
  - Os DADOS que costumavam sair errados à mão são preenchidos pelo código a
    partir dos itens: tipo de bem (consumo/permanente), unidade, quantidade,
    valor total e valor por extenso, DFD. Assim ETP e TRP não divergem.

Saída em `saida/<numero>/`: ETP.docx, TRP.docx, ARP.docx, memorial.md,
pacote.md (tudo junto, para revisar), orcamentos.xlsx (formato do PME) e,
com pdf=True, TRP.pdf, ETP.pdf, ARP.pdf e anexo-VI.pdf (tabela + PDFs dos
orçamentos), prontos para o robô anexar no Mercúrio.
"""
from __future__ import annotations

from pathlib import Path

from comprasusp.documentos.checagem import INCISOS, checar, relatorio_md
from comprasusp.documentos.extenso import reais_por_extenso
from comprasusp.modelo import Demanda
from comprasusp.precos.memorial import brl, gerar_memorial

TITULOS_ETP = {
    "I": "Descrição da necessidade da contratação, considerado o problema a ser resolvido sob a perspectiva do interesse público.",
    "II": "Descrição dos requisitos da contratação necessários e suficientes à escolha da solução, prevendo critérios e práticas de sustentabilidade.",
    "III": "Levantamento de mercado, consistente na análise das alternativas possíveis, e justificativas técnica e econômica da escolha da solução a contratar.",
    "IV": "Descrição da solução como um todo, inclusive das exigências relacionadas à manutenção e à assistência técnica, quando for o caso.",
    "V": "Estimativa das quantidades a serem contratadas, acompanhadas das memórias de cálculo e dos documentos que lhe dão suporte.",
    "VI": "Estimativa do valor da contratação, acompanhada dos preços unitários referenciais, das memórias de cálculo e dos documentos que lhe dão suporte.",
    "VII": "Justificativas para o parcelamento ou não da contratação.",
    "VIII": "Contratações correlatas e/ou interdependentes.",
    "IX": "Demonstração da previsão da contratação no plano de contratações anual.",
    "X": "Demonstrativo dos resultados pretendidos em termos de economicidade e de melhor aproveitamento dos recursos.",
    "XI": "Providências a serem adotadas pela Administração previamente à celebração do contrato.",
    "XII": "Descrição de possíveis impactos ambientais e respectivas medidas mitigadoras.",
    "XIII": "Posicionamento conclusivo sobre a adequação da contratação para o atendimento da necessidade a que se destina.",
}
CAMPOS_TRP = {
    "1": "Definição sucinta do objeto", "2": "Especificação detalhada do objeto", "3": "Unidade de medida",
    "4": "Quantidade total", "5": "Vigência da contratação (dias)", "6": "Critérios de sustentabilidade",
    "7": "Subcontratação", "8": "Indicação de marcas", "9": "Exigência de amostras", "10": "Garantia complementar",
    "11": "Recebimento definitivo (dias)", "12": "Observações",
}
PADRAO_TRP = {"5": "30", "7": "Não", "8": "Não", "9": "Não", "10": "Não", "11": "30", "12": "Não há."}
ENDERECO = ("Departamento de Engenharia Mecânica, Av. Prof. Mello Moraes, 2231, CEP 05508-030, "
            "Cidade Universitária, São Paulo/SP")


def tipo_bem_cabecalho(d: Demanda) -> str:
    tipos = {i.tipo_bem for i in d.itens}
    if tipos == {"permanente"}:
        return "Bem Permanente"
    if tipos == {"consumo"}:
        return "Bem de Consumo"
    if tipos == {"servico"}:
        return "Serviço"
    return "Misto: " + ", ".join(sorted(tipos)) + " (avaliar separar demandas)"


def completar_textos(d: Demanda) -> dict:
    """Preenche o que pode ser calculado. Não sobrescreve texto já redigido, exceto campos numéricos do TRP."""
    t = {k: dict(v) if isinstance(v, dict) else v for k, v in (d.textos or {}).items()}
    etp = {str(k): v for k, v in (t.get("etp") or {}).items()}
    trp = {str(k): v for k, v in (t.get("trp") or {}).items()}
    total = d.valor_total
    if total is not None and not etp.get("VI"):
        etp["VI"] = (f"O valor total estimado da contratação é de {brl(total)} ({reais_por_extenso(total)}), "
                     f"conforme memorial e orçamentos em anexo. Verba: {d.verba}.")
    if not etp.get("IX"):
        if d.dfd:
            etp["IX"] = f"A contratação está prevista no Plano de Contratações Anual, conforme DFD nº {d.dfd} da UASG 102103."
        elif d.justificativa_fora_pca:
            etp["IX"] = f"Contratação fora do PCA. Justificativa: {d.justificativa_fora_pca}"
    if not etp.get("V"):
        etp["V"] = "\n".join(f"Item {n}: {i.quantidade:g} {i.unidade} de {i.descricao}." for n, i in enumerate(d.itens, 1))
    # TRP: campos numéricos sempre vêm dos itens (fonte única)
    trp["tipo_bem"] = tipo_bem_cabecalho(d)
    trp["3"] = "; ".join(f"Item {n}: {i.unidade}" for n, i in enumerate(d.itens, 1))
    trp["4"] = "; ".join(f"Item {n}: {i.quantidade:g}" for n, i in enumerate(d.itens, 1))
    for k, v in PADRAO_TRP.items():
        trp.setdefault(k, v)
    t["etp"], t["trp"] = etp, trp
    return t


def _md(d: Demanda, t: dict, memorial: str, relatorio: str) -> str:
    num = d.numero or "(nova)"
    s = [f"# Pacote da demanda {num}", "", f"**Finalidade:** {d.finalidade}", ""]
    s += ["## TRP: Termo de Referência Preliminar", "", f"**Tipo:** {t['trp']['tipo_bem']}  ",
          f"**Local de entrega:** {ENDERECO}", ""]
    for k, nome in CAMPOS_TRP.items():
        s += [f"**{k}. {nome}**", "", str(t["trp"].get(k) or "PENDENTE"), ""]
    s += ["## ETP: Estudo Técnico Preliminar", "", f"DEMANDA DE COMPRA Nº {num}", ""]
    for k in INCISOS:
        s += [f"**{k} - {TITULOS_ETP[k]}**", "", str(t["etp"].get(k) or "PENDENTE"), ""]
    s += ["## ARP: Análise de Risco Preliminar", "", "| Risco | Prob. | Impacto | Mitigação | Solução |", "|---|---|---|---|---|"]
    for r in t.get("arp") or []:
        s.append(f"| {r.get('risco')} | {r.get('probabilidade')} | {r.get('impacto')} | {r.get('mitigacao')} | {r.get('solucao')} |")
    s += ["", memorial, "", relatorio]
    return "\n".join(s)


def _docx(titulo: str, blocos: list[tuple[str, str]], caminho: Path, subtitulo: str = "") -> None:
    from docx import Document
    from docx.shared import Pt

    doc = Document()
    estilo = doc.styles["Normal"]
    estilo.font.name = "Arial"
    estilo.font.size = Pt(11)
    doc.add_paragraph("UNIVERSIDADE DE SÃO PAULO - ESCOLA POLITÉCNICA - DEPARTAMENTO DE ENGENHARIA MECÂNICA")
    doc.add_heading(titulo, level=1)
    if subtitulo:
        doc.add_paragraph(subtitulo)
    for cab, texto in blocos:
        p = doc.add_paragraph()
        p.add_run(cab).bold = True
        for par in str(texto or "PENDENTE").split("\n"):
            doc.add_paragraph(par)
    doc.add_paragraph("")
    doc.add_paragraph("RASCUNHO gerado pelo comprasusp. Revisar antes de anexar e assinar no USPAssina.").italic = True
    doc.save(str(caminho))


def gerar_pacote(d: Demanda, pasta_saida: str | Path, catalogo: list[dict] | None = None, docx: bool = True,
                 pdf: bool = False, base: str | Path | None = None) -> dict:
    """Gera o pacote. `base` é a pasta do YAML (para achar os PDFs dos orçamentos)."""
    pasta = Path(pasta_saida)
    pasta.mkdir(parents=True, exist_ok=True)
    memorial = gerar_memorial(d, aplicar=True)  # define preco_estimado antes do resto
    t = completar_textos(d)
    d.textos = t
    relatorio = relatorio_md(checar(d, catalogo=catalogo))
    from comprasusp import riscos as licoes  # padrões de compras que já deram errado
    relatorio += "\n\n" + licoes.relatorio_md(licoes.avaliar(d, catalogo))
    arquivos = {}
    (pasta / "memorial.md").write_text(memorial, encoding="utf-8")
    (pasta / "checagem.md").write_text(relatorio, encoding="utf-8")
    (pasta / "pacote.md").write_text(_md(d, t, memorial, relatorio), encoding="utf-8")
    arquivos.update(memorial=pasta / "memorial.md", checagem=pasta / "checagem.md", pacote=pasta / "pacote.md")
    if docx:
        num = d.numero or "(nova)"
        _docx("ESTUDO TÉCNICO PRELIMINAR", [(f"{k} - {TITULOS_ETP[k]}", t["etp"].get(k)) for k in INCISOS],
              pasta / "ETP.docx", f"DEMANDA DE COMPRA Nº {num}")
        blocos = [("Tipo", t["trp"]["tipo_bem"]), ("Local de entrega", ENDERECO)]
        blocos += [(f"{k}. {n}", t["trp"].get(k)) for k, n in CAMPOS_TRP.items()]
        _docx("TERMO DE REFERÊNCIA PRELIMINAR (TRP) - FORNECIMENTO", blocos, pasta / "TRP.docx", f"Demanda {num}")
        riscos = [(r.get("risco", ""), f"Probabilidade {r.get('probabilidade')} · Impacto {r.get('impacto')} · "
                   f"Mitigação {r.get('mitigacao')}\nSolução: {r.get('solucao')}") for r in t.get("arp") or []]
        _docx("ANÁLISE DE RISCO PRELIMINAR", riscos or [("Riscos", "PENDENTE")], pasta / "ARP.docx", f"Demanda {num}")
        arquivos.update(etp=pasta / "ETP.docx", trp=pasta / "TRP.docx", arp=pasta / "ARP.docx")
    if any(i.orcamentos for i in d.itens):
        from comprasusp.precos.planilha import gerar_planilha
        arquivos["planilha"] = gerar_planilha(d, pasta / "orcamentos.xlsx")
    if pdf:
        arquivos.update(gerar_pdfs(d, t, pasta, base))
    return arquivos


def gerar_pdfs(d: Demanda, t: dict, pasta: Path, base: str | Path | None = None) -> dict:
    """TRP, ETP, ARP e anexo do inciso VI em PDF. Os orçamentos dos fornecedores entram no anexo VI."""
    from comprasusp.documentos import pdf as P

    pasta = Path(pasta)
    tabela = pasta / "_tabela-VI.pdf"
    P.html_para_pdf({
        pasta / "TRP.pdf": P.html_trp(d, t, CAMPOS_TRP, ENDERECO),
        pasta / "ETP.pdf": P.html_etp(d, t, TITULOS_ETP, INCISOS),
        pasta / "ARP.pdf": P.html_arp(d, t),
        tabela: P.html_anexo_vi(d),
    })
    base = Path(base) if base else Path.cwd()
    anexos = [base / o.arquivo for i in d.itens for o in i.orcamentos if o.arquivo]
    anexo, faltando = P.juntar_pdfs([tabela, *anexos], pasta / "anexo-VI.pdf")
    tabela.unlink(missing_ok=True)
    saida = {"trp_pdf": pasta / "TRP.pdf", "etp_pdf": pasta / "ETP.pdf", "arp_pdf": pasta / "ARP.pdf", "anexo_vi": anexo}
    if faltando:
        saida["orcamentos_faltando"] = faltando
    sem_arquivo = sum(1 for i in d.itens for o in i.orcamentos if not o.arquivo)
    if sem_arquivo:
        saida["orcamentos_sem_pdf"] = sem_arquivo
    return saida
