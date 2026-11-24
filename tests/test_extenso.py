import pytest

from comprasusp.documentos.extenso import reais_por_extenso


@pytest.mark.parametrize("valor,esperado", [
    (1469.02, "mil quatrocentos e sessenta e nove reais e dois centavos"),  # erro real: dossiê dizia "setenta e dois"
    (1600, "mil e seiscentos reais"),
    (100, "cem reais"),
    (101.5, "cento e um reais e cinquenta centavos"),
    (1, "um real"),
    (0.01, "um centavo"),
    (1_000_000, "um milhão de reais"),
    (1_200_000, "um milhão e duzentos mil reais"),
    (83349.36, "oitenta e três mil trezentos e quarenta e nove reais e trinta e seis centavos"),
])
def test_extenso(valor, esperado):
    assert reais_por_extenso(valor) == esperado
