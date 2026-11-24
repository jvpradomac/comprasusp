from comprasusp.auditoria import auditar_texto
from comprasusp.documentos.extenso import extenso_para_numero
from comprasusp.reaproveitar import demanda_de_dossie, incisos_etp
from comprasusp.dossie import ler_texto
from conftest import FIX

ETP = """
UNIVERSIDADE DE SÃO PAULO
 ESTUDO TÉCNICO PRELIMINAR
I - Descrição da necessidade da contratação, considerado o problema a ser resolvido sob a perspectiva do interesse
público.
As pilhas abastecem os multímetros do laboratório.
II - Descrição dos requisitos.
Pilha alcalina 9V.
VI - Estimativa do valor da contratação.
O valor total estimado da contratação é de R$ 1.469,02 (mil quatrocentos e sessenta e nove reais e setenta e dois
centavos) conforme memorial.
☐ Bem de Consumo;
☒ Bem Permanente;
"""


def base():
    return (FIX / "dossie_ficticio.txt").read_text(encoding="utf-8").split("UNIVERSIDADE DE SÃO PAULO")[0]


def test_extenso_inverso():
    assert extenso_para_numero("mil e seiscentos reais") == (1600.0, [])
    assert extenso_para_numero("cento e sessenta mil, seiscentos e vinte e dois reais e dezenove centavos")[0] == 160622.19
    assert extenso_para_numero("três mil, novescentos e quinze reais")[0] is None
    assert extenso_para_numero("três mil, sete reais e vinte e e seis centavos")[1] == ["'e' repetido"]


def test_auditoria_acha_extenso_e_tipo():
    r = auditar_texto(base() + ETP)
    tipos = {e.tipo for e in r.erros}
    assert "EXTENSO_ERRADO" in tipos  # 1.469,02 escrito como "setenta e dois centavos"
    assert "VALOR_DIVERGENTE" not in tipos  # 1.469,02 bate com o cabeçalho
    # um item é consumo (33903050) e o outro permanente: o TRP com "Permanente" combina com um deles
    assert "TIPO_BEM" not in tipos


def test_auditoria_valor_divergente():
    r = auditar_texto(base() + ETP.replace("R$ 1.469,02 (mil quatrocentos e sessenta e nove reais e setenta e dois\ncentavos)",
                                           "R$ 1.600,00 (mil e seiscentos reais)"))
    assert [e.tipo for e in r.erros] == ["VALOR_DIVERGENTE"]


def test_incisos_e_reaproveitar():
    inc = incisos_etp(ETP)
    assert inc["I"] == "As pilhas abastecem os multímetros do laboratório."
    assert inc["II"] == "Pilha alcalina 9V."
    d = ler_texto(base() + ETP)
    nova = demanda_de_dossie(d)
    assert nova.dfd is None and nova.itens[0].orcamentos == [] and nova.itens[0].preco_estimado is None
    assert nova.itens[0].codigos.cod_bem == 6775039
    assert "VI" not in nova.textos["etp"] and nova.textos["etp"]["I"]
    assert "/" not in nova.itens[0].descricao
