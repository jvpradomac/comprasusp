"""Lições dos erros: procura numa demanda os padrões que já fizeram compras do PME darem errado.

De onde vêm as regras: dos dossiês de 2026 organizados no Drive pelo setor de compras do PME. Dos 54
dossiês, 13 itens ficaram FRACASSADOS, 8 CANCELADOS, 3 DESERTOS e 1 REVOGADO. Cada
regra abaixo cita os casos reais que a motivaram (veja dados/licoes_erros.csv e
docs/licoes-dos-erros.md).

  R1 CODIGO_X_PEDIDO   O código escolhido descreve outro produto (o mais comum):
                       60560 suporte de PAREDE com código de PEDESTAL DE CHÃO;
                       168 barômetro de coluna de mercúrio com código de medidor DIGITAL;
                       14525 forno de FUSÃO com código de forno de MUFLA.
  R2 NUMERO_X_CODIGO   Mesma grandeza com valores diferentes no código e no pedido:
                       84833 chave de partida 2 CV com código de 4 CV/12 A.
  R3 PRECO_DISPERSO    Orçamento muito abaixo dos outros puxa a média e o pregão fracassa:
                       84833 R$ 212 x R$ 450 x R$ 565 (fracassou; refeita com R$ 449 a R$ 617).
  R4 PRODUTOS_DIFERENTES  Os 3 orçamentos são de modelos diferentes: 70913 impressora
                       (R$ 1.892 a R$ 4.409, três modelos); 67360 bancada (R$ 3.198 a R$ 6.900).
  R5 BAIXO_VALOR       Itens de poucos reais em pregão não atraem ninguém: 96610 (lixas,
                       trinchas, espátulas: 10 fracassados e 1 deserto); 131114 pilhas
                       (cancelado, refeito por adiantamento); 9750 bateria (revogado, refeito
                       por adiantamento "conforme orientação do setor de Compras").
  R6 PRODUTO_CONTROLADO  Produto que exige licença/registro (inflamável, pesticida,
                       mercúrio) fica deserto: 131386 querosene e cupinicida; 96610 thinner.
  R7 LUXO              Termos de artigo de luxo (art. 20 da Lei 14.133): 61639 "mouse gamer"
                       RGB, cancelado.
  R8 COPIA_E_COLA      ETP que fala de outro objeto: 70913 (impressora) cita "monitor".
  R9 TIPO_BEM          Item de despesa de consumo (3390) com "Bem Permanente" no TRP, ou o
                       contrário: 84833 e 262154 (chave de partida).

Nada aqui é proibição: é um alerta com o motivo e o caso real, para a pessoa decidir.
"""
from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field

from comprasusp.codigos.busca import normalizar
from comprasusp.dossie import tipo_por_despesa
from comprasusp.modelo import Demanda, Item


@dataclass
class Risco:
    nivel: str  # ALTO | MEDIO | INFO
    regra: str
    item: int | None
    detalhe: str
    caso_real: str = ""
    sugestao: str = ""

    def __str__(self) -> str:
        onde = f"item {self.item}: " if self.item else ""
        txt = f"[{self.nivel}] {self.regra} - {onde}{self.detalhe}"
        if self.sugestao:
            txt += f" Sugestão: {self.sugestao}"
        if self.caso_real:
            txt += f" (Já aconteceu: {self.caso_real}.)"
        return txt


# --------------------------------------------------------------------------- R1
# Grupos de termos que se excluem. Se o código usa um lado e o pedido só o outro, alerta.
# Terceiro campo: palavra que precisa estar no código para a regra valer (None = sempre).
CONFLITOS: list[tuple[str, list[str], list[str], str | None]] = [
    ("forma de montagem", ["parede", "teto", "fixo de parede"], ["pedestal", "piso", "chao", "rodizio", "rodizios", "carrinho"], "suporte"),
    ("princípio de medição", ["digital", "eletronico"], ["coluna de mercurio", "analogico", "torricelli", "ponteiro"], None),
    ("tipo de forno", ["mufla"], ["fusao", "derreter", "fundicao", "inducao"], "forno"),
    ("alimentação elétrica", ["monofasico", "monofasica"], ["trifasico", "trifasica"], None),
    ("recarga", ["nao recarregavel", "nao recarregaveis", "alcalina"], ["recarregavel", "recarregaveis", "nimh", "ion-litio"], None),
    ("uso", ["cozinha industrial"], ["laboratorio", "laboratorial"], None),
    ("quantidade de telas", ["para 02 tvs", "para 2 tvs", "duas tvs"], ["um televisor", "1 televisor", "televisor de"], None),
]

PALAVRAS_VAZIAS = set("""de da do das dos para com sem em e ou a o as os por tipo uso unidade compra item
outros outras geral demais acessorios equipamento equipamentos material materiais artigos especificacoes
conforme trp minimo minima maximo maxima""".split())


def _tem(texto_norm: str, termo: str) -> bool:
    return f" {normalizar(termo)} " in f" {texto_norm} "


def conflitos_codigo(texto_catalogo: str, texto_pedido: str) -> list[str]:
    """Devolve frases explicando cada conflito entre o que o código descreve e o que se pede."""
    cat, ped = normalizar(texto_catalogo), normalizar(texto_pedido)
    achados = []
    for nome, lado_a, lado_b, contexto in CONFLITOS:
        if contexto and not _tem(cat, contexto):
            continue
        for de, para in ((lado_a, lado_b), (lado_b, lado_a)):
            # "nao recarregavel" contém "recarregavel": tira os termos do outro lado antes de procurar
            cat_l, ped_l = f" {cat} ", f" {ped} "
            for t in para:
                cat_l = cat_l.replace(f" {normalizar(t)} ", " ")
            for t in de:
                ped_l = ped_l.replace(f" {normalizar(t)} ", " ")
            no_cat = [t for t in de if _tem(cat_l, t)]
            no_ped = [t for t in para if _tem(ped_l, t)]
            if no_cat and no_ped and not any(_tem(ped, t) for t in de):
                achados.append(f"{nome}: o código diz '{no_cat[0]}', o pedido diz '{no_ped[0]}'")
                break
    return achados


def nome_do_catalogo(descricao_grupo: str) -> str:
    """'GRUPO / CLASSE / FORNO DE MUFLA / /' -> 'FORNO DE MUFLA' (o último trecho com texto)."""
    partes = [p.strip() for p in descricao_grupo.split("/") if p.strip()]
    return partes[-1] if partes else descricao_grupo


def palavras_chave_ausentes(nome_catalogo: str, texto_pedido: str) -> list[str]:
    """Palavras do nome do item no catálogo, se NENHUMA delas aparece no pedido (senão, lista vazia)."""
    ped = f" {normalizar(texto_pedido)} "
    significativas = [w for w in normalizar(nome_catalogo).split() if len(w) >= 4 and w not in PALAVRAS_VAZIAS]
    if not significativas:
        return []
    for w in significativas:
        raiz = w[:-1] if w.endswith("s") else w
        if f" {raiz[:6]}" in ped:
            return []
    return significativas


# --------------------------------------------------------------------------- R2
# Só grandezas "fortes", que definem o produto. Medidas em mm/cm/m, A, V e W aparecem demais
# em listas e faixas e geravam alarme falso nos 54 dossiês de teste.
UNIDADES = {"cv": "cv", "hp": "hp", "kw": "kw", "kg": "kg", "ppm": "ppm", "polegadas": "pol",
            "litros": "l", "ah": "ah", "mah": "mah", "rpm": "rpm", "bar": "bar", "kva": "kva"}
FATOR: dict[str, float] = {}
RE_MEDIDA = re.compile(r"(\d+(?:[.,]\d+)?)\s?(polegadas|litros|kva|cv|hp|kw|mah|ah|kg|ppm|rpm|bar)(?![\w])", re.I)


def medidas(texto: str) -> dict[str, set[float]]:
    out: dict[str, set[float]] = {}
    for m in RE_MEDIDA.finditer(texto):
        u = m.group(2).lower()
        try:
            v = float(m.group(1).replace(".", "").replace(",", ".")) if m.group(1).count(".") > 1 else float(m.group(1).replace(",", "."))
        except ValueError:
            continue
        v *= FATOR.get(u, 1)
        out.setdefault(UNIDADES[u], set()).add(v)
    return out


def numeros_divergentes(texto_catalogo: str, texto_pedido: str, tolerancia: float = 0.15) -> list[str]:
    """Grandezas citadas nos dois textos sem nenhum valor parecido (±15%)."""
    mc, mp = medidas(texto_catalogo), medidas(texto_pedido)
    out = []
    for u in sorted(set(mc) & set(mp)):
        if len(mc[u]) > 2 or len(mp[u]) > 2:  # listas de valores: comparação não é confiável
            continue
        perto = any(abs(a - b) <= tolerancia * max(a, b) for a in mc[u] for b in mp[u])
        if not perto:
            fmt = lambda s: ", ".join(f"{x:g}" for x in sorted(s))
            out.append(f"{u}: código {fmt(mc[u])} x pedido {fmt(mp[u])}")
    return out


# --------------------------------------------------------------------------- R3/R4
def analisar_precos(valores: list[float]) -> list[tuple[str, str]]:
    """Recebe preços unitários (com frete). Devolve (nivel, frase)."""
    out = []
    v = [x for x in valores if x and x > 0]
    if len(v) < 3:
        out.append(("MEDIO", f"só {len(v)} orçamento(s); o padrão do PME e do TCE é ter 3"))
    if len(v) < 2:
        return out
    razao = max(v) / min(v)
    if razao >= 1.5:
        out.append(("ALTO" if razao >= 2 else "MEDIO",
                    f"o maior orçamento é {razao:.1f} vezes o menor (R$ {min(v):,.2f} a R$ {max(v):,.2f})"
                    .replace(",", "X").replace(".", ",").replace("X", ".")))
    for i, x in enumerate(v):
        outros = v[:i] + v[i + 1:]
        if len(outros) >= 2:
            ref = statistics.median(outros)
            if x < 0.7 * ref:
                out.append(("ALTO", f"um orçamento (R$ {x:,.2f}) está {1 - x / ref:.0%} abaixo dos demais e puxa a média para baixo"
                            .replace(",", "X").replace(".", ",").replace("X", ".")))
            elif x > 1.5 * ref:
                out.append(("MEDIO", f"um orçamento (R$ {x:,.2f}) está {x / ref - 1:.0%} acima dos demais"
                            .replace(",", "X").replace(".", ",").replace("X", ".")))
    return out


# --------------------------------------------------------------------------- R6/R7/R8
CONTROLADOS = ["querosene", "cupinicida", "inseticida", "pesticida", "raticida", "thinner", "aguarras",
               "solvente", "acido sulfurico", "acido cloridrico", "acido nitrico", "acetona", "alcool etilico",
               "coluna de mercurio", "mercurio metalico", "gas inflamavel", "explosivo"]
LUXO = ["gamer", "rgb", "luxo", "top de linha", "edicao especial"]
# Objetos com nome inconfundível (palavras como "suporte" e "bancada" aparecem em qualquer ETP).
OBJETOS = ["monitor", "impressora", "mouse", "teclado", "notebook", "computador", "televisor", "cadeira",
           "armario", "fechadura", "lousa", "persiana", "forno", "termografo", "osciloscopio", "inversor",
           "roteador", "multimetro", "nobreak", "geladeira", "projetor"]


def controlados(texto: str) -> list[str]:
    n = f" {normalizar(texto)} "
    achou = []
    for t in CONTROLADOS:
        tn = normalizar(t)
        if f" {tn}" in n and f" sem {tn}" not in n and f" livre de {tn}" not in n:
            achou.append(t)
    return achou


def luxo(texto: str) -> list[str]:
    n = f" {normalizar(texto)} "
    return [t for t in LUXO if f" {normalizar(t)} " in n]


def objetos_estranhos(texto_etp: str, texto_objeto: str) -> list[str]:
    """Objetos citados no ETP que não aparecem na descrição dos itens (sinal de copia-e-cola)."""
    etp, obj = f" {normalizar(texto_etp)} ", f" {normalizar(texto_objeto)} "
    return [o for o in OBJETOS if re.search(rf" {o}(es|s)? ", etp) and not re.search(rf" {o}", obj)]


# --------------------------------------------------------------------------- demanda inteira
LIMITE_BAIXO_VALOR_TOTAL = 1500.0
LIMITE_BAIXO_VALOR_ITEM = 20.0


def _texto_item(item: Item) -> str:
    return " ; ".join([item.descricao] + list(item.requisitos))


def _texto_catalogo(item: Item, catalogo: list[dict] | None) -> str:
    c = item.codigos
    if c.descricao_catalogo:
        return c.descricao_catalogo
    if catalogo and c.cod_bem:
        for l in catalogo:
            if l.get("cod_bem") == str(c.cod_bem):
                return f"{l.get('descricao', '')} | {l.get('caracteristicas', '')}"
    return ""


def avaliar(demanda: Demanda, catalogo: list[dict] | None = None, trp_tipo_bem: str | None = None) -> list[Risco]:
    riscos: list[Risco] = []
    textos = demanda.textos or {}
    etp = " ".join(str(v) for v in (textos.get("etp") or {}).values())
    trp2 = str((textos.get("trp") or {}).get("2") or (textos.get("trp") or {}).get(2) or "")
    objeto = " ".join(_texto_item(i) for i in demanda.itens) + " " + demanda.finalidade + " " + trp2

    for n, item in enumerate(demanda.itens, 1):
        pedido = _texto_item(item)
        cat = _texto_catalogo(item, catalogo)
        if cat:
            for c in conflitos_codigo(cat, pedido + " " + trp2):
                riscos.append(Risco("ALTO", "CODIGO_X_PEDIDO", n, c,
                                    "60560 suporte de parede com código de pedestal de chão (cancelado); 168 barômetro "
                                    "de mercúrio com código de medidor digital (fracassado)",
                                    "procure outro Cód.Bem/CATMAT cujas características batam com o pedido."))
            faltam = palavras_chave_ausentes(nome_do_catalogo(cat.split("|")[0]), pedido + " " + trp2)
            if faltam:
                riscos.append(Risco("MEDIO", "CODIGO_X_PEDIDO", n,
                                    f"nenhuma palavra do nome do item no catálogo ('{' '.join(faltam)}') aparece no pedido",
                                    "60560 suporte de parede com código de pedestal (cancelado)",
                                    "confira se o código é mesmo deste produto."))
            for d in numeros_divergentes(cat, pedido + " " + trp2):
                riscos.append(Risco("MEDIO", "NUMERO_X_CODIGO", n, d,
                                    "84833 chave de partida de 2 CV com código de 4 CV (fracassado)",
                                    "o fornecedor oferta o que está no código: escolha um código com a mesma medida, "
                                    "ou deixe a medida como mínimo/faixa."))
        elif item.codigos.cod_bem:
            riscos.append(Risco("INFO", "CODIGO_X_PEDIDO", n,
                                "sem a descrição do catálogo deste Cód.Bem; não deu para comparar com o pedido",
                                sugestao="cole a descrição e as características do código em codigos.descricao_catalogo."))

        valores = [o.preco_unitario + (o.frete or 0) / (item.quantidade or 1) for o in item.orcamentos]
        for nivel, frase in analisar_precos(valores) if item.orcamentos else []:
            riscos.append(Risco(nivel, "PRECO_DISPERSO", n, frase,
                                "84833 chave de partida: R$ 212 x R$ 450 x R$ 565, pregão fracassado; refeita como 262154 "
                                "com R$ 449 a R$ 617",
                                "troque o orçamento destoante por outro do mesmo produto; não use preço promocional."))
        modelos = {normalizar(o.produto) for o in item.orcamentos if o.produto}
        if len(modelos) > 1:
            riscos.append(Risco("MEDIO", "PRODUTOS_DIFERENTES", n,
                                f"os orçamentos são de {len(modelos)} produtos diferentes: " + "; ".join(sorted(modelos)),
                                "70913 impressora com orçamentos de três modelos (R$ 1.892 a R$ 4.409)",
                                "cote o mesmo produto (ou equivalentes que atendam o TRP) em todos os fornecedores."))
        if item.preco_estimado and item.preco_estimado < LIMITE_BAIXO_VALOR_ITEM and demanda.tipo == "Compra":
            riscos.append(Risco("MEDIO", "BAIXO_VALOR", n,
                                f"preço unitário de R$ {item.preco_estimado:.2f}".replace(".", ","),
                                "96610 itens de pintura de R$ 1 a R$ 25: 10 fracassados e 1 deserto",
                                "agrupe com outros itens parecidos, ou pergunte ao setor de Compras se cabe adiantamento."))
        esperado = tipo_por_despesa(item.codigos.item_despesa)
        marcado = trp_tipo_bem or item.tipo_bem
        if esperado and marcado and esperado != marcado:
            riscos.append(Risco("ALTO", "TIPO_BEM", n,
                                f"item de despesa {item.codigos.item_despesa} é de '{esperado}', mas está marcado '{marcado}'",
                                "84833 e 262154 chave de partida: despesa 33903054 (consumo) com 'Bem Permanente' no TRP",
                                "marque no TRP o tipo que corresponde ao item de despesa."))

    total = demanda.valor_total
    if total is not None and total < LIMITE_BAIXO_VALOR_TOTAL and demanda.tipo == "Compra":
        riscos.append(Risco("MEDIO", "BAIXO_VALOR", None,
                            f"valor total de R$ {total:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."),
                            "131114 pilhas (cancelada, refeita por adiantamento); 9750 bateria (revogada, refeita por "
                            "adiantamento por orientação de Compras)",
                            "confirme com o setor de Compras se o caminho é pregão ou adiantamento."))
    for t in sorted(set(controlados(objeto))):
        riscos.append(Risco("ALTO", "PRODUTO_CONTROLADO", None, f"'{t}' costuma exigir licença, registro ou transporte especial",
                            "131386 querosene e cupinicida (desertos); 96610 thinner (deserto)",
                            "confirme se há fornecedor habilitado; considere separar este item em outra demanda."))
    for t in sorted(set(luxo(objeto))):
        riscos.append(Risco("ALTO", "LUXO", None, f"o termo '{t}' caracteriza artigo de luxo (art. 20 da Lei 14.133)",
                            "61639 mouse gamer RGB (cancelado)",
                            "descreva só o desempenho necessário (ex.: sensor de 1.600 dpi, 5 botões) e justifique o uso."))
    if etp:
        for o in objetos_estranhos(etp, objeto):
            riscos.append(Risco("MEDIO", "COPIA_E_COLA", None, f"o ETP cita '{o}', que não é objeto desta demanda",
                                "70913 impressora com ETP falando em 'monitor'",
                                "revise o inciso; texto reaproveitado de outra demanda."))
    ordem = {"ALTO": 0, "MEDIO": 1, "INFO": 2}
    return sorted(riscos, key=lambda r: (ordem[r.nivel], r.item or 0))


def resumo(riscos: list[Risco]) -> str:
    a = sum(r.nivel == "ALTO" for r in riscos)
    m = sum(r.nivel == "MEDIO" for r in riscos)
    if not riscos or (a == 0 and m == 0):
        return "Nenhum padrão de erro conhecido encontrado."
    return f"{a} risco(s) alto(s) e {m} médio(s) parecidos com compras que já deram errado."


def relatorio_md(riscos: list[Risco]) -> str:
    linhas = ["## Lições dos erros (padrões de compras que já deram errado)", "", resumo(riscos), ""]
    for r in riscos:
        linhas.append(f"- {r}")
    return "\n".join(linhas)
