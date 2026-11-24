from comprasusp.comprasgov_api import ComprasGov


class Resp:
    def __init__(self, status, dados=None):
        self.status_code, self._d, self.text = status, dados or {}, ""

    def json(self):
        return self._d


class SessaoFalsa:
    def __init__(self):
        self.headers, self.urls = {}, []

    def get(self, url, params=None, timeout=None):
        self.urls.append((url, dict(params or {})))
        if "modulo-material/" in url:  # primeira grafia "não existe"
            return Resp(404)
        pagina = params.get("pagina", 1)
        return Resp(200, {"resultado": [{"codigoItem": pagina}], "paginasRestantes": 1 if pagina == 1 else 0})


def test_tenta_as_duas_grafias_e_pagina():
    s = SessaoFalsa()
    api = ComprasGov(sessao=s, usar_cache=False, pausa=0)
    r = api.buscar_material("pilha")
    assert [x["codigoItem"] for x in r] == [1, 2]
    assert "modulomaterial/4_consultarItemMaterial" in s.urls[-1][0]
    assert s.urls[-1][1]["descricaoItem"] == "pilha"
    # depois de descobrir a grafia certa, não tenta mais a errada
    n = len(s.urls)
    api.buscar_material("cabo")
    assert all("modulo-material/" not in u for u, _ in s.urls[n:])
