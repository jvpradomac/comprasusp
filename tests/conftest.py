import copy
from pathlib import Path

import pytest

from comprasusp.modelo import carregar

RAIZ = Path(__file__).resolve().parents[1]
FIX = Path(__file__).parent / "fixtures"


@pytest.fixture
def demanda():
    return carregar(RAIZ / "exemplos" / "demanda-exemplo.yaml")


@pytest.fixture
def catalogo():
    return [
        {"catmat": "368173", "cod_mat": "327786", "cod_bem": "6775039", "classe": "6135", "cod_contabiliza": "1805975",
         "item_despesa": "33903036, 33903050", "tipo_bem": "consumo", "unidade": "UNIDADE", "preco_unitario": "25.00",
         "descricao": "BATERIAS NAO RECARREGAVEIS BATERIA PORTATIL NAO RECARREGAVEL",
         "caracteristicas": "TIPO: TIPO ALCALINA | VOLTAGEM: NA VOLTAGEM DE 9V", "demanda": "202600000001"},
        {"catmat": "319796", "cod_mat": "327808", "cod_bem": "8761680", "classe": "6135", "cod_contabiliza": "1",
         "item_despesa": "33903050", "tipo_bem": "consumo", "unidade": "CARTELA 4 UNIDADE", "preco_unitario": "25.35",
         "descricao": "BATERIAS NAO RECARREGAVEIS PILHA", "caracteristicas": "TIPO: ALCALINA | VOLTAGEM: 1,5V | TAMANHO: AAA",
         "demanda": "202600000002"},
        {"catmat": "475379", "cod_mat": "328260", "cod_bem": "9925260", "classe": "6130", "cod_contabiliza": "2",
         "item_despesa": "44905234", "tipo_bem": "permanente", "unidade": "UNIDADE", "preco_unitario": "1722.29",
         "descricao": "CONVERSORES ELETRICOS NAO ROTATIVOS INVERSOR FREQUENCIA", "caracteristicas": "POTENCIA 2 CV",
         "demanda": "202600000003"},
    ]
