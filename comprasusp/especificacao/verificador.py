"""Verificador de descrição de item.

O equilíbrio que a reunião pediu:
  - Descrição GENÉRICA demais  -> chega material ruim (qualquer coisa serve).
  - Descrição RESTRITIVA demais -> direciona para uma marca, a compra fica
    deserta (ninguém oferta) ou cara, e pode ser questionada pela auditoria.

O verificador é uma primeira peneira automática, sem IA. Ele aponta:
  1. Marcas ou modelos citados (lista em marcas.txt).
  2. Números exatos sem tolerância ("8,7 V" em vez de "mínimo 8,4 V").
  3. Termos vagos sem critério ("boa qualidade", "resistente", "padrão").
  4. Ausência de requisitos mínimos (descrição muito curta, sem medida/norma).
  5. Exigências que costumam afastar fornecedores (cor/dimensão exatas sem motivo,
     "original", "importado", "exclusivo").

Depois disso, o comando do Claude /advogado-do-diabo faz a revisão crítica com
o contexto do uso real (veja .claude/commands/advogado-do-diabo.md).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from comprasusp.codigos.busca import normalizar

ARQ_MARCAS = Path(__file__).with_name("marcas.txt")

TERMOS_VAGOS = [
    "boa qualidade", "alta qualidade", "resistente", "padrao", "adequado", "adequada",
    "similar", "diversos", "diversas", "variados", "conforme necessidade", "tamanho medio", "uso geral",
    "primeira linha", "robusto", "durável", "duravel",
]
TERMOS_RESTRITIVOS = [
    "original", "importado", "exclusivo", "exclusivamente", "somente da marca", "unica marca", "modelo",
    "referencia", "part number", "p/n", "codigo do fabricante",
]
RE_NUMERO_UNIDADE = re.compile(
    r"(?<![\w.,])(\d+(?:[.,]\d+)?)\s?(v|mm|cm|m|kg|g|w|kw|a|ma|mah|hz|khz|l|ml|bar|psi|°c|c|rpm|pol|\")\b", re.I
)
RE_TOLERANCIA = re.compile(
    r"(\bminim|\bmaxim|\bate\b|\ba partir\b|\bentre\b|\baprox|\+/-|±|\bou superior|\bou inferior|\bou maior|"
    r"\bou menor|\bou melhor|\bou mais|>=|<=|\bfaixa\b|\bnominal\b)", re.I
)
RE_NORMA = re.compile(r"\b(nbr|abnt|iso|iec|inmetro|astm|din|nr-?\d+|anvisa)\b", re.I)


@dataclass
class Apontamento:
    nivel: str  # RESTRITIVO | GENERICO | ATENCAO
    trecho: str
    motivo: str
    sugestao: str

    def __str__(self) -> str:
        return f"[{self.nivel}] \"{self.trecho}\": {self.motivo} Sugestão: {self.sugestao}"


def carregar_marcas(caminho: Path = ARQ_MARCAS) -> list[str]:
    return [l.strip().lower() for l in caminho.read_text(encoding="utf-8").splitlines()
            if l.strip() and not l.startswith("#")]


def verificar(descricao: str, requisitos: list[str] | None = None, marcas: list[str] | None = None,
              tipo_bem: str | None = None) -> list[Apontamento]:
    texto = " ; ".join([descricao] + list(requisitos or []))
    norm = normalizar(texto)
    norm_sp = f" {norm} "
    marcas = carregar_marcas() if marcas is None else marcas
    ap: list[Apontamento] = []

    for marca in marcas:
        if f" {normalizar(marca)} " in norm_sp:
            equivalente = "equivalente" in norm or "similar" in norm
            ap.append(Apontamento(
                "RESTRITIVO" if not equivalente else "ATENCAO", marca,
                "marca citada na descrição." + ("" if not equivalente else " Há 'equivalente/similar', mas exige justificativa."),
                "descreva a característica técnica que faz essa marca servir (desempenho, compatibilidade, norma)."))

    for termo in TERMOS_RESTRITIVOS:
        if f" {normalizar(termo)} " in norm_sp:
            ap.append(Apontamento("RESTRITIVO", termo, "termo que costuma direcionar ou afastar fornecedores.",
                                  "troque por requisito verificável, ou justifique a compatibilidade exigida."))

    for termo in TERMOS_VAGOS:
        if f" {normalizar(termo)} " in norm_sp:
            ap.append(Apontamento("GENERICO", termo, "termo vago, sem critério que o fornecedor ou o recebedor consiga conferir.",
                                  "troque por medida, norma, material ou desempenho mínimo."))

    # números exatos sem tolerância: olha a vizinhança de cada medida
    sem_tol = []
    for m in RE_NUMERO_UNIDADE.finditer(texto):
        bruto = texto[max(0, m.start() - 40): m.end() + 25]
        if not (RE_TOLERANCIA.search(normalizar(bruto)) or RE_TOLERANCIA.search(bruto)):
            sem_tol.append(m.group(0))
    if len(sem_tol) >= 2:
        ap.append(Apontamento("RESTRITIVO", ", ".join(sem_tol[:6]),
                              "várias medidas exatas sem tolerância: um produto 0,1 fora já é desclassificado e a compra pode ficar deserta.",
                              "use 'mínimo', 'máximo', faixa ou '±' quando o valor exato não for essencial."))
    elif sem_tol:
        ap.append(Apontamento("ATENCAO", sem_tol[0], "medida exata sem tolerância.",
                              "confirme se precisa ser exatamente esse valor; senão use mínimo/máximo/faixa."))

    palavras = len(norm.split())
    tem_medida = bool(RE_NUMERO_UNIDADE.search(texto))
    if palavras < 8 or not (tem_medida or RE_NORMA.search(texto)):
        ap.append(Apontamento("GENERICO", descricao[:60],
                              "descrição curta ou sem nenhuma medida/norma: qualquer produto atende, risco de chegar material ruim.",
                              "inclua material, dimensões ou capacidade mínima, norma técnica, garantia e o que deve acompanhar."))
    if tipo_bem == "permanente" and not re.search(r"garantia", norm):
        ap.append(Apontamento("ATENCAO", "garantia", "não há prazo de garantia.",
                              "para equipamentos, peça 'garantia mínima de 12 meses'."))
    return ap


def resumo(aps: list[Apontamento]) -> str:
    r = sum(a.nivel == "RESTRITIVO" for a in aps)
    g = sum(a.nivel == "GENERICO" for a in aps)
    if r and g:
        return "Descrição ao mesmo tempo vaga e restritiva: reescrever."
    if r:
        return "Descrição restritiva: risco de direcionamento, compra deserta ou cara."
    if g:
        return "Descrição genérica: risco de receber material ruim."
    return "Sem problemas óbvios. Ainda vale a revisão do /advogado-do-diabo."
