"""Leitor dos dossiês PDF do Mercúrio.

O que faz: abre o PDF de uma demanda já concluída (o "dossiê" que fica no Drive)
e extrai a parte técnica de cada item: classe, códigos (Cód.Mat., Cód.Bem,
Cód.Contabiliza, Cód.Compras Gov), quantidade, unidade, preço, item de despesa,
descrição e características.

Para que serve: com isso montamos o catálogo `dados/catalogo_usado.csv`, a
"memória" de quais combinações de códigos o PME já usou e foram aceitas. É o
ponto de partida da busca de códigos, que a reunião apontou como a parte mais
difícil do processo.

Privacidade: o leitor descarta de propósito requisitante, telefone, e-mail e
nomes. Só a parte técnica do item vai para o catálogo.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field, asdict
from pathlib import Path

RE_DEMANDA = re.compile(r"Demanda de Compra N[ºo°]\s*(\d+)\s*-\s*Ano\s*(\d{4})")
RE_FINALIDADE = re.compile(r"Finalidade:\s*(.+?)(?:\nData de Cadastro|\n\S+:)", re.S)
RE_VALOR_TOTAL = re.compile(r"Valor Total Estimado:\s*([\d.]+,\d+)")
RE_DFD = re.compile(r"DFD PNCP:\s*(\S+)")
# Linha do item: nº, classe, Cód.Mat, Cód.Bem, Cód.Contabiliza, [Cód.Compras Gov], qtd, unidade, situação
RE_LINHA_ITEM = re.compile(
    r"^(?P<item>\d{1,3})\s+(?P<classe>\d{2,5})\s+(?P<mat>\d{4,8})\s+(?P<bem>\d{5,8})\s+"
    r"(?P<contab>\d{1,8})\s+(?:(?P<catmat>\d{3,7})\s+)?(?P<qtd>[\d.]+(?:,\d+)?)\s+"
    r"(?P<unid>.+?)\s+(?P<sit>Conclu[íi]do|Para compras|Em \w+|Cancelad[oa]|\S+)$"
)
RE_PRECO = re.compile(r"^(?P<preco>[\d.]+,\d{2,4})\b(?P<resto>.*)$")
RE_DESPESA = re.compile(r"\b(3390\d{4}|4490\d{4})\b")
RE_CARAC = re.compile(r"^-\s*([^:]+):\s*(.*)$")


def tipo_por_despesa(item_despesa: str | None) -> str:
    """Natureza da despesa -> tipo de bem.

    4490xxxx = material permanente; 339030xx = material de consumo;
    3390(36|39|40)xx = serviço. Se houver mais de um, vale o primeiro.
    """
    if not item_despesa:
        return ""
    primeiro = item_despesa.split(",")[0].strip()
    if primeiro.startswith("4490"):
        return "permanente"
    if primeiro.startswith("339030"):
        return "consumo"
    if primeiro.startswith("3390"):
        return "servico"
    return ""


def _num(txt: str) -> float:
    return float(txt.replace(".", "").replace(",", "."))


@dataclass
class ItemDossie:
    demanda: str
    item: int
    classe: int
    cod_mat: int
    cod_bem: int
    cod_contabiliza: int
    catmat: int | None
    quantidade: float
    unidade: str
    preco_unitario: float | None = None
    item_despesa: str | None = None
    descricao_grupo: str = ""
    caracteristicas: dict[str, str] = field(default_factory=dict)
    complemento: str = ""

    @property
    def tipo_bem(self) -> str:
        return tipo_por_despesa(self.item_despesa)

    def descricao_curta(self) -> str:
        tipo = self.caracteristicas.get("TIPO") or self.caracteristicas.get("NOME") or ""
        ultimo = self.descricao_grupo.split("  ")[-1]
        ultimo = " ".join(ultimo.replace("/", " ").split())
        partes = [ultimo, tipo]
        return " - ".join(p for p in partes if p)


@dataclass
class Dossie:
    arquivo: str
    numero: str | None
    dfd: str | None
    valor_total: float | None
    finalidade: str | None
    itens: list[ItemDossie]
    texto_etp: str = ""


def extrair_texto(caminho: str | Path) -> str:
    import logging

    from pypdf import PdfReader

    logging.getLogger("pypdf").setLevel(logging.ERROR)  # avisos de fonte não atrapalham a leitura

    leitor = PdfReader(str(caminho))
    return "\n".join((p.extract_text() or "") for p in leitor.pages)


def ler_texto(texto: str, arquivo: str = "") -> Dossie:
    """Lê o texto já extraído de um dossiê. Separado de `ler_pdf` para facilitar testes."""
    m = RE_DEMANDA.search(texto)
    numero = f"{m.group(2)}{int(m.group(1)):08d}" if m else None
    corte_etp = texto.find("ESTUDO TÉCNICO PRELIMINAR")
    parte_demanda = texto if corte_etp < 0 else texto[:corte_etp]
    texto_etp = "" if corte_etp < 0 else texto[corte_etp:]

    vt = RE_VALOR_TOTAL.search(parte_demanda)
    dfd = RE_DFD.search(parte_demanda)
    fin = RE_FINALIDADE.search(parte_demanda)

    linhas = [l.strip() for l in parte_demanda.splitlines()]
    itens: list[ItemDossie] = []
    atual: ItemDossie | None = None
    modo = None
    for linha in linhas:
        if not linha or linha.startswith("Demanda 20") and "Página" in linha:
            continue
        mi = RE_LINHA_ITEM.match(linha)
        if mi:
            atual = ItemDossie(
                demanda=numero or "",
                item=int(mi["item"]),
                classe=int(mi["classe"]),
                cod_mat=int(mi["mat"]),
                cod_bem=int(mi["bem"]),
                cod_contabiliza=int(mi["contab"]),
                catmat=int(mi["catmat"]) if mi["catmat"] else None,
                quantidade=_num(mi["qtd"]),
                unidade=re.sub(r"\s+Para$", "", mi["unid"].strip()),
            )
            itens.append(atual)
            modo = "aguarda_preco"
            continue
        if atual is None:
            continue
        if linha.startswith("Preço Unitário"):
            modo = "preco"
            continue
        if modo == "preco":
            mp = RE_PRECO.match(linha)
            if mp:
                atual.preco_unitario = _num(mp["preco"])
                despesas = RE_DESPESA.findall(mp["resto"])
                atual.item_despesa = ", ".join(despesas) or None
            modo = None
            continue
        if linha.startswith("Descrição - Grupo"):
            modo = "descricao"
            continue
        if linha.startswith("Características"):
            modo = "carac"
            continue
        if linha.startswith("Complemento:"):
            modo = "complemento"
            resto = linha[len("Complemento:"):].strip()
            if resto:
                atual.complemento += resto
            continue
        if linha.startswith("Utilizado o catálogo"):
            modo = None
            continue
        if modo == "descricao":
            atual.descricao_grupo = (atual.descricao_grupo + " " + linha).strip()
        elif modo == "carac":
            mc = RE_CARAC.match(linha)
            if mc:
                chave = mc.group(1).strip().upper()
                atual.caracteristicas[chave] = mc.group(2).strip()
            elif atual.caracteristicas:  # continuação da característica anterior
                ultima = list(atual.caracteristicas)[-1]
                atual.caracteristicas[ultima] += " " + linha
        elif modo == "complemento":
            atual.complemento = (atual.complemento + " " + linha).strip()

    return Dossie(
        arquivo=arquivo,
        numero=numero,
        dfd=dfd.group(1) if dfd else None,
        valor_total=_num(vt.group(1)) if vt else None,
        finalidade=" ".join(fin.group(1).split()) if fin else None,
        itens=itens,
        texto_etp=texto_etp,
    )


def ler_pdf(caminho: str | Path) -> Dossie:
    return ler_texto(extrair_texto(caminho), arquivo=Path(caminho).name)


CAMPOS_CATALOGO = [
    "catmat", "cod_mat", "cod_bem", "classe", "cod_contabiliza", "item_despesa", "tipo_bem",
    "unidade", "preco_unitario", "descricao", "caracteristicas", "demanda",
]


def linha_catalogo(it: ItemDossie) -> dict:
    return {
        "catmat": it.catmat or "",
        "cod_mat": it.cod_mat,
        "cod_bem": it.cod_bem,
        "classe": it.classe,
        "cod_contabiliza": it.cod_contabiliza,
        "item_despesa": it.item_despesa or "",
        "tipo_bem": it.tipo_bem,
        "unidade": it.unidade,
        "preco_unitario": "" if it.preco_unitario is None else f"{it.preco_unitario:.2f}",
        "descricao": " ".join(it.descricao_grupo.split()),
        "caracteristicas": " | ".join(f"{k}: {v}" for k, v in it.caracteristicas.items()),
        "demanda": it.demanda,
    }


def importar_pasta(pasta: str | Path, saida: str | Path) -> tuple[int, int, list[str]]:
    """Lê todos os PDFs de `pasta` e grava/atualiza o catálogo CSV em `saida`.

    Retorna (nº de dossiês lidos, nº de itens, lista de arquivos com problema).
    """
    pasta, saida = Path(pasta), Path(saida)
    linhas: dict[tuple, dict] = {}
    if saida.exists():
        with saida.open(encoding="utf-8") as f:
            for l in csv.DictReader(f):
                linhas[(l["demanda"], l["cod_mat"], l["cod_bem"])] = l
    lidos, problemas = 0, []
    for pdf in sorted(pasta.glob("*.pdf")):
        try:
            d = ler_pdf(pdf)
        except Exception as e:  # PDF corrompido ou protegido
            problemas.append(f"{pdf.name}: {e}")
            continue
        if not d.itens:
            problemas.append(f"{pdf.name}: nenhum item reconhecido")
            continue
        lidos += 1
        for it in d.itens:
            l = linha_catalogo(it)
            linhas[(l["demanda"], str(l["cod_mat"]), str(l["cod_bem"]))] = l
    saida.parent.mkdir(parents=True, exist_ok=True)
    with saida.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS_CATALOGO)
        w.writeheader()
        for l in sorted(linhas.values(), key=lambda x: (str(x["demanda"]), str(x["cod_mat"]))):
            w.writerow({k: l.get(k, "") for k in CAMPOS_CATALOGO})
    return lidos, len(linhas), problemas
