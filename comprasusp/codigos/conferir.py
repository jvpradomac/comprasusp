"""Conferência dos códigos de um item ("os códigos batem?").

Erros reais que encontramos nos dossiês do PME e que esta conferência pega:
  - Item de despesa 4490 (permanente) com texto dizendo "bem de consumo", e o contrário.
  - CATMAT ausente, inativo ou de um produto diferente do descrito.
  - Cód.Mat./Cód.Bem que nunca apareceram juntos com aquele CATMAT.
  - Unidade do item diferente da unidade usada antes para o mesmo Cód.Bem.

Cada verificação devolve OK, ALERTA ou FALTA, com a explicação em português.
"""
from __future__ import annotations

from dataclasses import dataclass

from rapidfuzz import fuzz

from comprasusp.codigos.busca import carregar_catalogo, normalizar
from comprasusp.dossie import tipo_por_despesa
from comprasusp.modelo import Item


@dataclass
class Achado:
    status: str  # OK | ALERTA | FALTA
    regra: str
    detalhe: str

    def __str__(self) -> str:
        return f"[{self.status}] {self.regra}: {self.detalhe}"


def conferir_item(item: Item, catalogo: list[dict] | None = None, api=None) -> list[Achado]:
    c = item.codigos
    catalogo = carregar_catalogo() if catalogo is None else catalogo
    achados: list[Achado] = []

    # 1. Campos obrigatórios
    for nome, valor in [("CATMAT (Cód. Compras Gov)", c.catmat), ("Cód.Mat.", c.cod_mat), ("Cód.Bem", c.cod_bem),
                        ("Classe", c.classe), ("Item de despesa", c.item_despesa)]:
        if not valor:
            achados.append(Achado("FALTA", nome, "não preenchido"))
    if c.cod_bem and len(str(c.cod_bem)) != 7:
        achados.append(Achado("ALERTA", "Cód.Bem", f"{c.cod_bem} não tem 7 dígitos (padrão BEC/SP)"))

    # 2. Tipo de bem x item de despesa
    if c.item_despesa:
        esperado = tipo_por_despesa(c.item_despesa)
        if esperado and esperado != item.tipo_bem:
            achados.append(Achado("ALERTA", "Tipo de bem x item de despesa",
                                  f"item de despesa {c.item_despesa} indica '{esperado}', mas o item está como "
                                  f"'{item.tipo_bem}'. Isso já causou TRP com 'Bem Permanente' para pilhas."))
        else:
            achados.append(Achado("OK", "Tipo de bem x item de despesa", f"{c.item_despesa} = {esperado}"))

    # 3. Combinação já usada pelo PME?
    if c.cod_bem:
        mesmos = [l for l in catalogo if l.get("cod_bem") == str(c.cod_bem)]
        if mesmos:
            catmats = {l["catmat"] for l in mesmos if l.get("catmat")}
            if c.catmat and catmats and str(c.catmat) not in catmats:
                achados.append(Achado("ALERTA", "Combinação de códigos",
                                      f"Cód.Bem {c.cod_bem} já foi usado com CATMAT {', '.join(sorted(catmats))}, "
                                      f"não com {c.catmat}. Confirme qual está certo."))
            else:
                achados.append(Achado("OK", "Combinação de códigos",
                                      f"Cód.Bem {c.cod_bem} já usado em {len(mesmos)} demanda(s) do PME"))
            unidades = {l["unidade"].upper() for l in mesmos if l.get("unidade")}
            if unidades and item.unidade.upper() not in unidades:
                achados.append(Achado("ALERTA", "Unidade", f"antes usada: {', '.join(sorted(unidades))}; agora: {item.unidade}"))
            despesas = {d.strip() for l in mesmos for d in (l.get("item_despesa") or "").split(",") if d.strip()}
            atuais = {d.strip() for d in (c.item_despesa or "").split(",") if d.strip()}
            if atuais and despesas and not atuais & despesas:
                achados.append(Achado("ALERTA", "Item de despesa",
                                      f"para este Cód.Bem o PME usou {', '.join(sorted(despesas))}"))
        else:
            achados.append(Achado("ALERTA", "Combinação de códigos",
                                  f"Cód.Bem {c.cod_bem} nunca apareceu nos dossiês do PME. Não é erro, mas confira no catálogo."))

    # 4. CATMAT no Compras.gov (online, opcional)
    if c.catmat and api is not None:
        try:
            res = api.buscar_material(codigo_item=c.catmat, so_ativos=False)
        except Exception as e:
            achados.append(Achado("ALERTA", "CATMAT online", f"não deu para consultar: {e}"))
        else:
            if not res:
                achados.append(Achado("FALTA", "CATMAT online", f"{c.catmat} não encontrado no Compras.gov"))
            else:
                r = res[0]
                ativo = r.get("statusItem")
                if ativo is False or str(ativo).lower() == "false":
                    achados.append(Achado("FALTA", "CATMAT online", f"{c.catmat} está INATIVO"))
                nota = fuzz.token_set_ratio(normalizar(item.descricao), normalizar(r.get("descricaoItem", "")))
                status = "OK" if nota >= 50 else "ALERTA"
                achados.append(Achado(status, "CATMAT x descrição",
                                      f"semelhança {nota:.0f}/100 com '{(r.get('descricaoItem') or '')[:120]}'"))
    return achados
