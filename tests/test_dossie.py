import csv

from comprasusp.dossie import importar_pasta, ler_texto, tipo_por_despesa
from conftest import FIX


def test_le_cabecalho_e_itens():
    d = ler_texto((FIX / "dossie_ficticio.txt").read_text(encoding="utf-8"))
    assert d.numero == "202600099999"
    assert d.dfd == "102103-1234/2025"
    assert d.valor_total == 1469.02
    assert len(d.itens) == 2  # a linha repetida dentro do ETP é ignorada
    i1, i2 = d.itens
    assert (i1.classe, i1.cod_mat, i1.cod_bem, i1.cod_contabiliza, i1.catmat) == (6135, 327786, 6775039, 1805975, 368173)
    assert i1.quantidade == 30 and i1.unidade == "UNIDADE"
    assert i1.preco_unitario == 25.0
    assert i1.item_despesa == "33903036, 33903050"
    assert i1.caracteristicas["VOLTAGEM"] == "NA VOLTAGEM DE 9V"
    assert "RECARREGAVEL" in i1.descricao_grupo
    assert i1.complemento == "Pilha alcalina 9V."
    assert i2.catmat is None and i2.unidade == "CARTELA 4 UNIDADE"
    assert i2.caracteristicas["CAPACIDADE NOMINAL"].endswith("continuação da capacidade")
    assert i2.tipo_bem == "permanente"


def test_nao_guarda_dados_pessoais(tmp_path, monkeypatch):
    import comprasusp.dossie as dossie

    (tmp_path / "a.pdf").write_bytes(b"x")
    monkeypatch.setattr(dossie, "extrair_texto", lambda p: (FIX / "dossie_ficticio.txt").read_text(encoding="utf-8"))
    saida = tmp_path / "cat.csv"
    lidos, itens, problemas = importar_pasta(tmp_path, saida)
    assert (lidos, itens, problemas) == (1, 2, [])
    conteudo = saida.read_text(encoding="utf-8")
    assert "Fictícia" not in conteudo and "@" not in conteudo and "0000-0000" not in conteudo
    linhas = list(csv.DictReader(saida.open(encoding="utf-8")))
    assert linhas[0]["cod_bem"] == "6775039"


def test_tipo_por_despesa():
    assert tipo_por_despesa("44905234") == "permanente"
    assert tipo_por_despesa("33903050") == "consumo"
    assert tipo_por_despesa("33903999, 33903611") == "servico"
    assert tipo_por_despesa(None) == ""
