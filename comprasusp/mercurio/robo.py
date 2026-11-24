"""Robô assistido do Mercúrio (Playwright).

Ideia central: o robô digita, a pessoa decide.
  1. Abre um navegador NA MÁQUINA DO PME, com um perfil próprio
     (pasta ~/.comprasusp/navegador). Na primeira vez a pessoa faz login com a
     Senha Única dela, como sempre faz. O robô nunca vê nem guarda a senha.
  2. Espera a pessoa dizer "pronto" no terminal (ou detecta `sinal_logado`).
  3. Para cada campo, mostra o texto que vai escrever e pergunta [s/n/p].
     s = escreve, n = pula, p = pausa para a pessoa mexer à vontade.
  4. Nunca clica em botões de enviar/encaminhar/autorizar (lista em
     seletores.yaml). Ao final, a pessoa confere a tela e envia ela mesma.

Por que Playwright e não "computer use": é um script comum, roda sem custo de
IA, é previsível e fica no GitHub. O Claude ajuda a escrever o conteúdo; o
robô só transporta o conteúdo para as telas.
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import yaml

from comprasusp.documentos.gerar import completar_textos
from comprasusp.modelo import Demanda

PERFIL = Path(os.environ.get("COMPRASUSP_PERFIL", Path.home() / ".comprasusp" / "navegador"))
ARQ_SELETORES = Path(__file__).with_name("seletores.yaml")


class BotaoProibido(RuntimeError):
    pass


def carregar_seletores(caminho: str | Path | None = None) -> dict:
    return yaml.safe_load(Path(caminho or ARQ_SELETORES).read_text(encoding="utf-8"))


def localizar(page, seletor: str):
    if seletor.startswith("label="):
        return page.get_by_label(seletor[6:], exact=False).first
    return page.locator(seletor).first


@dataclass
class Passo:
    grupo: str
    campo: str
    seletor: str | None
    valor: str
    tipo: str = "texto"  # texto | upload | clique


@dataclass
class Resultado:
    preenchidos: list[str] = field(default_factory=list)
    pulados: list[str] = field(default_factory=list)
    manuais: list[tuple[str, str]] = field(default_factory=list)  # (campo, texto para colar)


def montar_passos(demanda: Demanda, sel: dict, trp_pdf: str | None = None) -> list[Passo]:
    """Traduz a demanda em uma lista de passos. Não toca no navegador (dá para testar e simular)."""
    t = completar_textos(demanda)
    passos: list[Passo] = []
    fr = (sel.get("folha_rosto") or {})
    if fr.get("aba"):
        passos.append(Passo("folha_rosto", "aba", fr["aba"], "", "clique"))
    for campo, valor in [("finalidade", demanda.finalidade), ("dfd", demanda.dfd),
                         ("justificativa_fora_pca", demanda.justificativa_fora_pca)]:
        if valor:
            passos.append(Passo("folha_rosto", campo, (fr.get("campos") or {}).get(campo), str(valor)))
    it = sel.get("itens") or {}
    for n, item in enumerate(demanda.itens, 1):
        c = item.codigos
        for campo, valor in [("cod_mat", c.cod_mat), ("cod_bem", c.cod_bem), ("catmat", c.catmat),
                             ("quantidade", f"{item.quantidade:g}"),
                             ("preco_unitario", f"{item.preco_estimado:.2f}".replace(".", ",") if item.preco_estimado else None),
                             ("complemento", "; ".join(item.requisitos) or None)]:
            if valor:
                passos.append(Passo(f"item {n}", campo, (it.get("campos") or {}).get(campo), str(valor)))
    etp = sel.get("etp") or {}
    if etp.get("aba"):
        passos.append(Passo("etp", "aba", etp["aba"], "", "clique"))
    for inciso, texto in (t.get("etp") or {}).items():
        if texto:
            passos.append(Passo("etp", f"inciso {inciso}", (etp.get("campos") or {}).get(str(inciso)), str(texto)))
    if etp.get("botao_salvar"):
        passos.append(Passo("etp", "salvar", etp["botao_salvar"], "", "clique"))
    trp = sel.get("trp") or {}
    if trp_pdf:
        if trp.get("aba"):
            passos.append(Passo("trp", "aba", trp["aba"], "", "clique"))
        passos.append(Passo("trp", "anexo PDF", trp.get("upload"), trp_pdf, "upload"))
    return passos


def _verificar_clique(el, proibidos: list[str]) -> None:
    rotulo = " ".join(filter(None, [el.inner_text() if el.count() else "", el.get_attribute("value") or "",
                                    el.get_attribute("title") or ""])).lower()
    for p in proibidos:
        if p.lower() in rotulo:
            raise BotaoProibido(f"o robô não clica em '{rotulo.strip()}' (contém '{p}'). Essa ação é da pessoa.")


def executar(page, passos: list[Passo], sel: dict, perguntar: Callable[[Passo], str] | None = None) -> Resultado:
    """Executa os passos numa página já aberta e logada.

    `perguntar` recebe o passo e devolve 's', 'n' ou 'p'. Sem ela, executa tudo (usado nos testes).
    """
    proibidos = sel.get("textos_proibidos") or []
    res = Resultado()
    for p in passos:
        nome = f"{p.grupo} / {p.campo}"
        if not p.seletor:
            res.manuais.append((nome, p.valor))
            continue
        resp = perguntar(p) if perguntar else "s"
        if resp == "p":
            page.pause()
            resp = perguntar(p) if perguntar else "s"
        if resp != "s":
            res.pulados.append(nome)
            continue
        el = localizar(page, p.seletor)
        if p.tipo == "clique":
            _verificar_clique(el, proibidos)
            el.click()
        elif p.tipo == "upload":
            el.set_input_files(p.valor)
        else:
            el.fill(p.valor)
        res.preenchidos.append(nome)
    return res


def _perguntar_terminal(p: Passo) -> str:
    previa = (p.valor[:300] + "...") if len(p.valor) > 300 else p.valor
    print(f"\n>>> {p.grupo} / {p.campo}")
    if previa:
        print(previa)
    while True:
        r = input("Preencher? [s]im / [n]ão / [p]ausar e mexer na tela: ").strip().lower()[:1]
        if r in ("s", "n", "p"):
            return r


def abrir_navegador(playwright, headless: bool = False):
    """Navegador com perfil persistente: o login fica salvo na máquina, não no código."""
    PERFIL.mkdir(parents=True, exist_ok=True)
    canal = os.environ.get("COMPRASUSP_CANAL")  # "chrome" ou "msedge" usa o navegador já instalado
    exe = os.environ.get("COMPRASUSP_CHROMIUM")
    kw = {"headless": headless}
    if canal:
        kw["channel"] = canal
    elif exe:
        kw["executable_path"] = exe
    ctx = playwright.chromium.launch_persistent_context(str(PERFIL), **kw)
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    return ctx, page


def esperar_login(page, sel: dict) -> None:
    page.goto(sel["url_inicial"])
    if sel.get("sinal_logado"):
        try:
            localizar(page, sel["sinal_logado"]).wait_for(timeout=3000)
            return
        except Exception:
            pass
    print("\nFaça login no Mercúrio na janela que abriu (Senha Única). O robô não vê a senha.")
    print("Abra a demanda que vai ser preenchida e volte aqui.")
    input("Quando a tela da demanda estiver aberta, aperte Enter... ")


def preencher(demanda: Demanda, trp_pdf: str | None = None, seletores: str | None = None, simular: bool = False) -> Resultado:
    sel = carregar_seletores(seletores)
    passos = montar_passos(demanda, sel, trp_pdf)
    if simular:
        res = Resultado()
        for p in passos:
            (res.manuais.append((f"{p.grupo} / {p.campo}", p.valor)) if not p.seletor
             else res.preenchidos.append(f"{p.grupo} / {p.campo} -> {p.seletor}"))
        return res
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        ctx, page = abrir_navegador(pw)
        try:
            esperar_login(page, sel)
            res = executar(page, passos, sel, _perguntar_terminal)
            print("\nPronto. Confira tudo na tela. Salvar/enviar é com você.")
            input("Aperte Enter para fechar o navegador... ")
        finally:
            ctx.close()
    return res


def gravar(seletores: str | None = None) -> None:
    """Abre o Mercúrio e o 'gravador' do Playwright para descobrir os seletores.

    A pessoa faz login ANTES de ligar a gravação, assim a senha nunca entra no
    que foi gravado. Depois clica em "Record" no Playwright Inspector e navega
    pelas abas. O inspector mostra os seletores; copie para seletores.yaml.
    """
    from playwright.sync_api import sync_playwright

    sel = carregar_seletores(seletores)
    with sync_playwright() as pw:
        ctx, page = abrir_navegador(pw)
        try:
            esperar_login(page, sel)
            print("\nVai abrir o Playwright Inspector. Clique em 'Record' e depois clique nos campos do Mercúrio.")
            print("NÃO clique em encaminhar/enviar. Para terminar, feche o Inspector.")
            page.pause()
        finally:
            ctx.close()


def imprimir_resultado(res: Resultado, saida=sys.stdout) -> None:
    if res.preenchidos:
        print("\nPreenchidos pelo robô:", file=saida)
        for n in res.preenchidos:
            print(f"  - {n}", file=saida)
    if res.pulados:
        print("\nPulados:", file=saida)
        for n in res.pulados:
            print(f"  - {n}", file=saida)
    if res.manuais:
        print("\nPara colar à mão (seletor ainda é TODO em seletores.yaml):", file=saida)
        for n, v in res.manuais:
            print(f"\n--- {n} ---\n{v}", file=saida)
