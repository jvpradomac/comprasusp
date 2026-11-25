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


def _xp(texto: str) -> str:
    """Texto para dentro de um XPath (os rótulos do Mercúrio não têm aspas simples)."""
    return texto.replace("'", "")


def _primeiro_visivel(loc):
    """Várias abas ficam no HTML ao mesmo tempo (escondidas): usa a primeira que está na tela."""
    try:
        for i in range(min(loc.count(), 30)):
            if loc.nth(i).is_visible():
                return loc.nth(i)
    except Exception:
        pass
    return loc.first


def _depois_do_rotulo(page, texto: str, alvo: str):
    rotulos = page.locator(f"xpath=//*[text()[contains(normalize-space(.),'{texto}')]]")
    return _primeiro_visivel(rotulos).locator(f"xpath=following::*{alvo}")


def localizar(page, seletor: str):
    """Transforma um seletor de seletores.yaml num localizador do Playwright."""
    if seletor.startswith("label="):
        return page.get_by_label(seletor[6:], exact=False).first
    if seletor.startswith("aba="):
        nome = _xp(seletor[4:])
        return page.locator(f"xpath=//*[self::a or self::li or self::span or self::div or self::button]"
                            f"[normalize-space(.)='{nome}']").last
    if seletor.startswith("botao="):
        t = _xp(seletor[6:])
        return _primeiro_visivel(page.locator(
            f"xpath=//*[(self::button or self::a or self::input[@type='button' or @type='submit']) and "
            f"(contains(normalize-space(.),'{t}') or contains(@value,'{t}'))]"))
    if seletor.startswith("campo="):
        t = _xp(seletor[6:])
        # 1º: rótulo HTML de verdade; 2º: a primeira caixa depois do texto do rótulo (tabelas de formulário)
        por_label = page.get_by_label(seletor[6:], exact=False)
        try:
            if por_label.count():
                return _primeiro_visivel(por_label)
        except Exception:
            pass
        return _depois_do_rotulo(page, t, "[self::textarea or self::select or self::input[not(@type='hidden') and "
                                          "not(@type='file') and not(@type='checkbox') and not(@type='button') and "
                                          "not(@type='submit')]][1]")
    if seletor.startswith("arquivo_de="):
        return _depois_do_rotulo(page, _xp(seletor[11:]), "[self::input[@type='file']][1]")
    return page.locator(seletor).first


@dataclass
class Passo:
    grupo: str
    campo: str
    seletor: str | None
    valor: str
    tipo: str = "texto"  # texto | upload | clique | espera (a pessoa faz algo na tela e aperta Enter)
    dica: str = ""       # o que dizer se o campo não puder ser preenchido pelo robô


@dataclass
class Resultado:
    preenchidos: list[str] = field(default_factory=list)
    pulados: list[str] = field(default_factory=list)
    manuais: list[tuple[str, str]] = field(default_factory=list)  # (campo, texto para colar)


def _brl(v: float) -> str:
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def montar_passos(demanda: Demanda, sel: dict, trp_pdf: str | None = None, anexo_vi_pdf: str | None = None) -> list[Passo]:
    """Traduz a demanda em uma lista de passos, na ordem das abas do Mercúrio.

    Não toca no navegador: dá para testar e simular. A ordem segue o documento do PME:
    Demanda -> Itens -> ETP (+ anexo do inciso VI) -> ARP -> TRP (anexo).
    """
    t = completar_textos(demanda)
    passos: list[Passo] = []
    pad = sel.get("padroes") or {}

    # ---- aba Demanda (aceita o nome antigo "folha_rosto")
    dm = sel.get("demanda") or sel.get("folha_rosto") or {}
    cd = dm.get("campos") or {}
    grupo = "demanda" if "demanda" in sel else "folha_rosto"
    if dm.get("aba"):
        passos.append(Passo(grupo, "aba", dm["aba"], "", "clique"))
    dfd_num = (demanda.dfd or "").split("-")[-1].lstrip("0") if demanda.dfd else None
    for campo, valor in [("unidade_despesa", pad.get("unidade_despesa")), ("centro_despesa", pad.get("centro_despesa")),
                         ("contratacao_pncp", demanda.contratacao_pncp or (f"DFD {dfd_num}" if dfd_num else None)),
                         ("endereco_entrega", pad.get("endereco_entrega")),
                         ("finalidade", demanda.finalidade), ("dfd", demanda.dfd),
                         ("justificativa_fora_pca", demanda.justificativa_fora_pca)]:
        if valor and (campo in cd or grupo == "folha_rosto"):
            passos.append(Passo(grupo, campo, cd.get(campo), str(valor)))
    if dm.get("botao_salvar"):
        passos.append(Passo(grupo, "salvar", dm["botao_salvar"], "", "clique"))

    # ---- aba Itens: a pessoa abre cada item; o robô preenche a sub-tela
    it = sel.get("itens") or {}
    ci = it.get("campos") or {}
    if it.get("aba") and demanda.itens:
        passos.append(Passo("itens", "aba", it["aba"], "", "clique"))
    for n, item in enumerate(demanda.itens, 1):
        c = item.codigos
        if it.get("titulo_subtela"):
            passos.append(Passo(f"item {n}", "abrir", it["titulo_subtela"],
                                f"Abra o item {n} ({item.descricao[:60]}) na lista da aba Itens.", "espera"))
        espec = "; ".join(item.requisitos) or item.descricao
        for campo, valor, dica in [
            ("cod_mat", c.cod_mat, "clique no botão '...' ao lado de Código do Material e procure este código"),
            ("cod_bem", c.cod_bem, "clique no botão '...' ao lado de Código do Bem e procure este código"),
            ("catmat", c.catmat, "digite o código ou use 'Consultar Catálogo Compras.gov.br'"),
            ("quantidade", f"{item.quantidade:g}".replace(".", ","), ""),
            ("preco_unitario", _brl(item.preco_estimado) if item.preco_estimado else None, ""),
            ("especificacao" if "especificacao" in ci else "complemento", espec, ""),
            ("catalogo_eletronico", "Sim" if "catalogo_eletronico" in ci else None, ""),
        ]:
            if valor:
                passos.append(Passo(f"item {n}", campo, ci.get(campo), str(valor), dica=dica))
        if it.get("botao_salvar"):
            passos.append(Passo(f"item {n}", "salvar", it["botao_salvar"], "", "clique"))

    # ---- aba ETP: um campo por inciso + anexo do inciso VI
    etp = sel.get("etp") or {}
    if etp.get("aba"):
        passos.append(Passo("etp", "aba", etp["aba"], "", "clique"))
    for inciso, texto in (t.get("etp") or {}).items():
        if texto:
            passos.append(Passo("etp", f"inciso {inciso}", (etp.get("campos") or {}).get(str(inciso)), str(texto)))
    if anexo_vi_pdf:
        passos.append(Passo("etp", "anexo do inciso VI", etp.get("anexo_vi"), anexo_vi_pdf, "upload"))
    if etp.get("botao_salvar"):
        passos.append(Passo("etp", "salvar", etp["botao_salvar"], "", "clique"))

    # ---- aba ARP: por enquanto a pessoa escolhe nas listas do Mercúrio
    for r in t.get("arp") or []:
        passos.append(Passo("arp", "risco", (sel.get("arp") or {}).get("botao_novo_risco"),
                            f"{r.get('risco')} | probabilidade {r.get('probabilidade')} | impacto {r.get('impacto')} | "
                            f"mitigação {r.get('mitigacao')} | solução: {r.get('solucao')}",
                            dica="escolha estas opções nas listas da aba ARP"))

    # ---- aba TRP: observação "Em anexo." + PDF
    trp = sel.get("trp") or {}
    if trp_pdf:
        if trp.get("aba"):
            passos.append(Passo("trp", "aba", trp["aba"], "", "clique"))
        if trp.get("observacoes"):
            passos.append(Passo("trp", "observações", trp["observacoes"], "Em anexo."))
        passos.append(Passo("trp", "anexo PDF", trp.get("upload"), trp_pdf, "upload"))
        if trp.get("botao_salvar"):
            passos.append(Passo("trp", "salvar", trp["botao_salvar"], "", "clique"))
    return passos


def _verificar_clique(el, proibidos: list[str]) -> None:
    rotulo = " ".join(filter(None, [el.inner_text() if el.count() else "", el.get_attribute("value") or "",
                                    el.get_attribute("title") or ""])).lower()
    for p in proibidos:
        if p.lower() in rotulo:
            raise BotaoProibido(f"o robô não clica em '{rotulo.strip()}' (contém '{p}'). Essa ação é da pessoa.")


def _escolher_opcao(el, valor: str) -> bool:
    """Lista (<select>): escolhe a primeira opção cujo texto contém o valor (sem acento/maiúscula)."""
    from comprasusp.codigos.busca import normalizar

    alvo = normalizar(valor)
    for txt in el.locator("option").all_inner_texts():
        if alvo and alvo in normalizar(txt):
            el.select_option(label=txt)
            return True
    return False


def executar(page, passos: list[Passo], sel: dict, perguntar: Callable[[Passo], str] | None = None) -> Resultado:
    """Executa os passos numa página já aberta e logada.

    `perguntar` recebe o passo e devolve 's', 'n' ou 'p'. Sem ela, executa tudo (usado nos testes).
    Campo que não existe, está cinza (só leitura) ou lista sem a opção certa: vira "colar à mão",
    com a dica do que fazer. O robô nunca trava por causa de um campo.
    """
    proibidos = sel.get("textos_proibidos") or []
    res = Resultado()
    try:
        page.set_default_timeout(int(sel.get("espera_ms") or 8000))  # campo que não aparece em 8 s vira manual
    except Exception:
        pass
    for p in passos:
        nome = f"{p.grupo} / {p.campo}"
        if p.tipo == "espera":
            if perguntar:
                print(f"\n>>> {p.valor}")
                input("Quando a tela estiver aberta, aperte Enter... ")
            continue
        if not p.seletor:
            res.manuais.append((nome, p.valor + (f"  ({p.dica})" if p.dica else "")))
            continue
        resp = perguntar(p) if perguntar else "s"
        if resp == "p":
            page.pause()
            resp = perguntar(p) if perguntar else "s"
        if resp != "s":
            res.pulados.append(nome)
            continue
        el = localizar(page, p.seletor)
        try:
            if p.tipo != "upload" and not el.count():
                raise LookupError("campo não encontrado na tela")
            if p.tipo == "clique":
                _verificar_clique(el, proibidos)
                el.click()
            elif p.tipo == "upload":
                el.set_input_files(p.valor)
            elif el.evaluate("e => e.tagName") == "SELECT":
                if not _escolher_opcao(el, p.valor):
                    raise LookupError("a lista não tem essa opção")
            elif not el.is_editable():
                raise LookupError("campo só de leitura")
            else:
                el.fill(p.valor)
        except BotaoProibido:
            raise
        except Exception as e:
            motivo = str(e).splitlines()[0][:80]
            res.manuais.append((nome, p.valor + f"  ({p.dica or motivo})"))
            continue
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


def preencher(demanda: Demanda, trp_pdf: str | None = None, seletores: str | None = None, simular: bool = False,
              anexo_vi_pdf: str | None = None) -> Resultado:
    sel = carregar_seletores(seletores)
    passos = montar_passos(demanda, sel, trp_pdf, anexo_vi_pdf)
    if simular:
        res = Resultado()
        for p in passos:
            if p.tipo == "espera":
                continue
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
        print("\nPara fazer à mão (o robô não achou o campo, ou o campo pede busca no Mercúrio):", file=saida)
        for n, v in res.manuais:
            print(f"\n--- {n} ---\n{v}", file=saida)
