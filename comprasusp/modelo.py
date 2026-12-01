"""Modelo de dados de uma demanda de compra.

Uma demanda é um arquivo YAML (veja exemplos/demanda-exemplo.yaml). Todos os
módulos leem e escrevem esse mesmo arquivo, então ele é o "centro" do sistema.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

import yaml

TIPOS_BEM = ("consumo", "permanente", "servico")


@dataclass
class Orcamento:
    fornecedor: str
    preco_unitario: float
    frete: float = 0.0
    data: str | None = None  # AAAA-MM-DD
    fonte: str = "fornecedor"  # fornecedor | varejo | pncp | comprasgov
    cnpj: str | None = None
    link: str | None = None
    produto: str | None = None  # modelo cotado (ex.: "Epson L5590"): orçamentos de produtos diferentes viram alerta
    arquivo: str | None = None  # PDF do orçamento (caminho relativo ao YAML): entra no anexo do inciso VI


@dataclass
class Codigos:
    catmat: int | None = None  # Cód. Compras.gov (CATMAT ou CATSER)
    cod_mat: int | None = None  # Cód. Mat. USP
    cod_bem: int | None = None  # Cód. Bem USP (catálogo BEC/SP)
    classe: int | None = None  # Classe contabiliza
    cod_contabiliza: int | None = None
    item_despesa: str | None = None  # ex.: 33903052
    pdm: int | None = None
    descricao_catalogo: str | None = None  # descrição + características do código no catálogo (para comparar com o pedido)


@dataclass
class Item:
    descricao: str
    quantidade: float
    unidade: str = "UNIDADE"
    tipo_bem: str = "consumo"
    requisitos: list[str] = field(default_factory=list)
    codigos: Codigos = field(default_factory=Codigos)
    orcamentos: list[Orcamento] = field(default_factory=list)
    preco_estimado: float | None = None  # preenchido pelo memorial

    @property
    def total_estimado(self) -> float | None:
        if self.preco_estimado is None:
            return None
        return round(self.preco_estimado * self.quantidade, 2)


@dataclass
class Demanda:
    finalidade: str
    necessidade: str
    verba: str
    itens: list[Item]
    tipo: str = "Compra"
    numero: str | None = None
    dfd: str | None = None
    contratacao_pncp: str | None = None
    justificativa_fora_pca: str | None = None
    local_uso: str | None = None
    requisitante: str | None = None
    responsaveis_recebimento: list[dict] = field(default_factory=list)
    responsaveis_uso: list[dict] = field(default_factory=list)
    contratacoes_correlatas: str | None = None
    providencias_previas: str | None = None
    valor_total_mercurio: float | None = None  # valor do cabeçalho no Mercúrio, se já existe
    textos: dict[str, Any] = field(default_factory=dict)  # textos redigidos (etp, trp, arp)

    @property
    def valor_total(self) -> float | None:
        totais = [i.total_estimado for i in self.itens]
        if not totais or any(t is None for t in totais):
            return None
        return round(sum(totais), 2)


def _item_de_dict(d: dict) -> Item:
    d = dict(d)
    cod = Codigos(**(d.pop("codigos", None) or {}))
    orc = [Orcamento(**o) for o in (d.pop("orcamentos", None) or [])]
    return Item(codigos=cod, orcamentos=orc, **d)


def carregar(caminho: str | Path) -> Demanda:
    dados = yaml.safe_load(Path(caminho).read_text(encoding="utf-8"))
    dados = dict(dados)
    itens = [_item_de_dict(i) for i in dados.pop("itens", [])]
    return Demanda(itens=itens, **dados)


def salvar(demanda: Demanda, caminho: str | Path) -> None:
    dados = asdict(demanda)
    Path(caminho).write_text(
        yaml.safe_dump(dados, allow_unicode=True, sort_keys=False, width=110),
        encoding="utf-8",
    )
