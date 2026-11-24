"""Cliente da API de Dados Abertos do Compras.gov.br e do PNCP.

O que faz: conversa com os serviços públicos do governo federal, sem senha:
  - Catálogo de materiais (CATMAT): procura códigos pelo texto da descrição,
    lista características de um código e unidades de fornecimento do PDM.
  - Pesquisa de preços: devolve preços que outros órgãos públicos realmente
    pagaram por um código CATMAT (é o "preço praticado").
  - PNCP: contratações publicadas, para usar como referência.

Documentação: https://dadosabertos.compras.gov.br/swagger-ui/index.html

Cuidado: o governo grafa os caminhos de dois jeitos (`modulo-material` e
`modulomaterial`). O cliente tenta os dois e guarda o que funcionou.
Se a rede do computador bloquear o site, os comandos avisam e seguem com o
catálogo local.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Iterator

import requests

BASE = "https://dadosabertos.compras.gov.br"
PNCP = "https://pncp.gov.br/api/consulta/v1"
CACHE = Path.home() / ".comprasusp" / "cache"

CAMINHOS = {
    "item_material": ["modulo-material/4_consultarItemMaterial", "modulomaterial/4_consultarItemMaterial"],
    "pdm_material": ["modulo-material/3_consultarPdmMaterial", "modulomaterial/3_consultarPdmMaterial"],
    "caracteristicas": [
        "modulo-material/7_consultarMaterialCaracteristicas",
        "modulomaterial/7_consultarMaterialCaracteristicas",
    ],
    "unidades": [
        "modulo-material/6_consultarMaterialUnidadeFornecimento",
        "modulomaterial/6_consultarMaterialUnidadeFornecimento",
    ],
    "item_servico": ["modulo-servico/6_consultarItemServico", "moduloservico/6_consultarItemServico"],
    "preco_material": ["modulo-pesquisa-preco/1_consultarMaterial", "modulo-pesquisapreco/1_consultarMaterial"],
    "preco_servico": ["modulo-pesquisa-preco/3_consultarServico", "modulo-pesquisapreco/3_consultarServico"],
}


class ErroAPI(RuntimeError):
    pass


class ComprasGov:
    def __init__(self, sessao: requests.Session | None = None, timeout: float = 30, usar_cache: bool = True,
                 pausa: float = 0.5):
        self.s = sessao or requests.Session()
        self.s.headers.setdefault("User-Agent", "comprasusp/0.1 (ferramenta interna)")
        self.timeout = timeout
        self.usar_cache = usar_cache
        self.pausa = pausa
        self._caminho_ok: dict[str, str] = {}

    # ---- infraestrutura -------------------------------------------------
    def _cache_arquivo(self, chave: str, params: dict) -> Path:
        nome = chave + "_" + "_".join(f"{k}-{v}" for k, v in sorted(params.items()))
        nome = "".join(c if c.isalnum() or c in "-_" else "_" for c in nome)[:180]
        return CACHE / f"{nome}.json"

    def _get(self, chave: str, params: dict) -> dict:
        arq = self._cache_arquivo(chave, params)
        if self.usar_cache and arq.exists() and time.time() - arq.stat().st_mtime < 7 * 86400:
            return json.loads(arq.read_text(encoding="utf-8"))
        caminhos = [self._caminho_ok[chave]] if chave in self._caminho_ok else CAMINHOS[chave]
        ultimo_erro: Exception | None = None
        for caminho in caminhos:
            try:
                r = self.s.get(f"{BASE}/{caminho}", params=params, timeout=self.timeout)
            except requests.RequestException as e:
                ultimo_erro = e
                continue
            if r.status_code == 404:
                ultimo_erro = ErroAPI(f"404 em {caminho}")
                continue
            if r.status_code >= 400:
                raise ErroAPI(f"{r.status_code} em {caminho}: {r.text[:200]}")
            self._caminho_ok[chave] = caminho
            dados = r.json()
            if self.usar_cache:
                arq.parent.mkdir(parents=True, exist_ok=True)
                arq.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
            time.sleep(self.pausa)
            return dados
        raise ErroAPI(f"Não consegui acessar o Compras.gov ({ultimo_erro}). Verifique a internet/proxy.")

    def _paginas(self, chave: str, params: dict, max_paginas: int = 5) -> Iterator[dict]:
        pagina = 1
        while pagina <= max_paginas:
            dados = self._get(chave, {**params, "pagina": pagina})
            for r in dados.get("resultado") or []:
                yield r
            if not dados.get("paginasRestantes"):
                break
            pagina += 1

    # ---- catálogo -------------------------------------------------------
    def buscar_material(self, texto: str | None = None, *, codigo_item: int | None = None,
                        codigo_pdm: int | None = None, codigo_classe: int | None = None,
                        so_ativos: bool = True, max_paginas: int = 2) -> list[dict]:
        params: dict[str, Any] = {"tamanhoPagina": 500}
        if texto:
            params["descricaoItem"] = texto
        if codigo_item:
            params["codigoItem"] = codigo_item
        if codigo_pdm:
            params["codigoPdm"] = codigo_pdm
        if codigo_classe:
            params["codigoClasse"] = codigo_classe
        if so_ativos:
            params["statusItem"] = "true"
        return list(self._paginas("item_material", params, max_paginas))

    def caracteristicas(self, codigo_item: int) -> list[dict]:
        return list(self._paginas("caracteristicas", {"codigoItem": codigo_item, "tamanhoPagina": 500}, 2))

    def unidades_fornecimento(self, codigo_pdm: int) -> list[dict]:
        return list(self._paginas("unidades", {"codigoPdm": codigo_pdm, "tamanhoPagina": 500}, 2))

    # ---- preços ---------------------------------------------------------
    def precos_material(self, catmat: int, *, estado: str | None = None, max_paginas: int = 4) -> list[dict]:
        params: dict[str, Any] = {"codigoItemCatalogo": catmat, "tamanhoPagina": 500}
        if estado:
            params["estado"] = estado
        return list(self._paginas("preco_material", params, max_paginas))

    def precos_servico(self, catser: int, *, max_paginas: int = 4) -> list[dict]:
        return list(self._paginas("preco_servico", {"codigoItemCatalogo": catser, "tamanhoPagina": 500}, max_paginas))


def pncp_contratacoes(data_inicial: str, data_final: str, *, modalidade: int = 8, cnpj: str | None = None,
                      pagina: int = 1, sessao: requests.Session | None = None) -> dict:
    """Contratações publicadas no PNCP (datas AAAAMMDD; modalidade 8 = dispensa, 6 = pregão eletrônico)."""
    s = sessao or requests.Session()
    params: dict[str, Any] = {"dataInicial": data_inicial, "dataFinal": data_final,
                              "codigoModalidadeContratacao": modalidade, "pagina": pagina, "tamanhoPagina": 50}
    if cnpj:
        params["cnpj"] = cnpj
    r = s.get(f"{PNCP}/contratacoes/publicacao", params=params, timeout=30)
    r.raise_for_status()
    return r.json()
