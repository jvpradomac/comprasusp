from comprasusp.codigos.busca import buscar_comprasgov, buscar_local
from comprasusp.codigos.conferir import conferir_item


def test_busca_local_prioriza_medida(catalogo):
    r = buscar_local("pilha alcalina 9v", catalogo)
    assert r[0].cod_bem == 6775039
    assert r[0].origem == "catalogo_pme"


def test_conferir_ok(demanda, catalogo):
    achados = conferir_item(demanda.itens[0], catalogo=catalogo)
    assert all(a.status == "OK" for a in achados), achados


def test_conferir_pega_tipo_errado_e_catmat_trocado(demanda, catalogo):
    it = demanda.itens[0]
    it.tipo_bem = "permanente"  # erro real: TRP com "Bem Permanente" para pilhas
    it.codigos.catmat = 319796
    status = {a.regra: a.status for a in conferir_item(it, catalogo=catalogo)}
    assert status["Tipo de bem x item de despesa"] == "ALERTA"
    assert status["Combinação de códigos"] == "ALERTA"


def test_conferir_falta_codigo(demanda):
    it = demanda.itens[0]
    it.codigos.catmat = None
    assert any(a.status == "FALTA" and "CATMAT" in a.regra for a in conferir_item(it, catalogo=[]))


class ApiFalsa:
    def buscar_material(self, texto=None, **kw):
        if kw.get("codigo_item"):
            return [{"codigoItem": kw["codigo_item"], "descricaoItem": "BATERIA ALCALINA 9V", "statusItem": False}]
        return [{"codigoItem": 1, "descricaoItem": "BATERIA ALCALINA 9 V", "codigoPdm": 10, "nomePdm": "BATERIA"},
                {"codigoItem": 2, "descricaoItem": "PAPEL SULFITE A4", "codigoPdm": 20, "nomePdm": "PAPEL"}]


def test_busca_online_ordena(catalogo):
    r = buscar_comprasgov("bateria alcalina 9v", api=ApiFalsa())
    assert r[0].catmat == 1


def test_conferir_catmat_inativo(demanda):
    achados = conferir_item(demanda.itens[0], catalogo=[], api=ApiFalsa())
    assert any(a.status == "FALTA" and "INATIVO" in a.detalhe for a in achados)
