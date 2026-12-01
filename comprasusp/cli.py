"""Linha de comando do comprasusp. Rode `comprasusp --help` para ver tudo.

Cada comando corresponde a uma etapa do processo de compra que discutimos na reunião:

  importar-dossies   aprende com demandas antigas (PDFs do Drive) -> catálogo de códigos
  auditar-dossies    acha erros em dossiês já enviados (valor, extenso, tipo de bem)
  reaproveitar       começa uma demanda nova a partir do PDF da compra do ano anterior
  buscar-codigo      procura códigos para um item novo (catálogo do PME + Compras.gov)
  conferir-codigos   confere se os códigos de uma demanda batem entre si
  verificar-descricao aponta descrição genérica (material ruim) ou restritiva (marca/deserta)
  pesquisar-precos   compara a estimativa com o que o governo pagou (sobrepreço / deserta)
  memorial           calcula o preço estimado a partir dos orçamentos
  gerar              gera ETP, TRP, ARP, memorial, planilha e checagem em saida/ (--pdf: PDFs prontos)
  pacote             faz tudo de uma vez: confere, checa, gera os PDFs e (opcional) abre o robô
  checar             roda só a checagem do pacote
  mercurio           preenche o Mercúrio com Playwright (pessoa logada, robô assistido)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def _utf8():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass


def cmd_importar(a):
    from comprasusp.dossie import importar_pasta

    lidos, itens, problemas = importar_pasta(a.pasta, a.saida)
    print(f"{lidos} dossiês lidos; catálogo com {itens} itens em {a.saida}")
    for p in problemas:
        print("  problema:", p)


def cmd_auditar(a):
    from comprasusp.auditoria import auditar_pasta, relatorio

    txt = relatorio(auditar_pasta(a.pasta))
    if a.saida:
        Path(a.saida).write_text(txt, encoding="utf-8")
        print(txt.split("## Detalhes")[0])
        print(f"Relatório completo em {a.saida}")
    else:
        print(txt)


def cmd_reaproveitar(a):
    from comprasusp.dossie import ler_pdf
    from comprasusp.modelo import salvar
    from comprasusp.reaproveitar import demanda_de_dossie

    d = ler_pdf(a.pdf)
    if not d.itens:
        sys.exit("Não reconheci itens nesse PDF. É um dossiê de demanda do Mercúrio?")
    nova = demanda_de_dossie(d, com_textos=not a.sem_textos)
    destino = Path(a.saida or RAIZ / "entrada" / f"repetir-{d.numero or Path(a.pdf).stem}.yaml")
    destino.parent.mkdir(parents=True, exist_ok=True)
    salvar(nova, destino)
    print(f"Criado {destino} a partir da demanda {d.numero}: {len(nova.itens)} item(ns), códigos e textos do ETP.")
    print("Atualize: DFD do ano, verba, quantidades, orçamentos NOVOS e o que mudou no uso.")


def cmd_buscar(a):
    from comprasusp.codigos.busca import buscar

    locais, remotos, aviso = buscar(a.texto, online=not a.offline)
    print(f"\n== Já usados pelo PME (catálogo local) para '{a.texto}' ==")
    if not locais:
        print("  nada parecido. Item novo para o departamento.")
    for c in locais:
        print(f"  [{c.nota:5.1f}] CATMAT {c.catmat or '—'} | Cód.Mat {c.cod_mat} | Cód.Bem {c.cod_bem} | classe {c.classe} | "
              f"despesa {c.item_despesa} ({c.tipo_bem}) | {c.unidade} | R$ {c.preco_referencia or '—'} | demanda {c.demanda}")
        print(f"          {c.descricao[:110]}")
        if a.detalhes:
            print(f"          {c.extra.get('caracteristicas', '')[:400]}")
    if not a.offline:
        print("\n== Compras.gov (CATMAT) ==")
        if aviso:
            print("  " + aviso)
        for c in remotos:
            print(f"  [{c.nota:5.1f}] CATMAT {c.catmat} | PDM {c.pdm} {c.extra.get('nomePdm') or ''} | {c.descricao[:100]}")
    print("\nDica: a combinação do catálogo local já passou por Compras. Prefira-a se a descrição bater.")


def cmd_conferir(a):
    from comprasusp.codigos.conferir import conferir_item
    from comprasusp.modelo import carregar

    d = carregar(a.demanda)
    api = None
    if not a.offline:
        from comprasusp.comprasgov_api import ComprasGov
        api = ComprasGov()
    for n, it in enumerate(d.itens, 1):
        print(f"\nItem {n}: {it.descricao}")
        for ach in conferir_item(it, api=api):
            print("  ", ach)


def cmd_verificar(a):
    from comprasusp.especificacao.verificador import resumo, verificar
    from comprasusp.modelo import carregar

    if a.demanda.endswith((".yaml", ".yml")):
        d = carregar(a.demanda)
        alvos = [(f"Item {n}: {i.descricao}", i.descricao, i.requisitos, i.tipo_bem) for n, i in enumerate(d.itens, 1)]
    else:
        alvos = [("Texto", a.demanda, [], None)]
    for nome, desc, req, tipo in alvos:
        aps = verificar(desc, req, tipo_bem=tipo)
        print(f"\n{nome}\n  => {resumo(aps)}")
        for ap in aps:
            print("   ", ap)


def cmd_precos(a):
    from comprasusp.comprasgov_api import ComprasGov
    from comprasusp.modelo import carregar
    from comprasusp.precos.memorial import estimar_item
    from comprasusp.precos.pesquisa import avaliar, estatisticas

    d = carregar(a.demanda)
    api = ComprasGov()
    for n, it in enumerate(d.itens, 1):
        print(f"\nItem {n}: {it.descricao} (CATMAT {it.codigos.catmat})")
        est = None
        if it.codigos.catmat:
            try:
                f = api.precos_servico if it.tipo_bem == "servico" else api.precos_material
                regs = f(it.codigos.catmat)
                est = estatisticas(regs, meses=a.meses)
                print(f"  Compras.gov: {est.n} preços úteis ({est.n_descartados} fora da curva). "
                      f"Mediana {est.mediana} | média {est.media} | faixa {est.minimo} a {est.maximo}")
                for r in est.amostra[:5]:
                    print(f"    {r.get('dataResultado', '')[:10]} {r.get('nomeUasg', '')[:40]} ({r.get('estado', '')}) "
                          f"R$ {r.get('precoUnitario')} {r.get('siglaUnidadeFornecimento', '')} {r.get('marca') or ''}")
            except Exception as e:
                print(f"  Compras.gov indisponível: {e}")
        for al in avaliar(estimar_item(it), est, it.orcamentos):
            print("  ", al)


def cmd_memorial(a):
    from comprasusp.modelo import carregar, salvar
    from comprasusp.precos.memorial import Politica, gerar_memorial

    d = carregar(a.demanda)
    txt = gerar_memorial(d, Politica(margem_varejo=a.margem, criterio=a.criterio))
    print(txt)
    if a.gravar:
        salvar(d, a.demanda)
        print(f"\nPreços estimados gravados em {a.demanda}")


def _saida(a, d) -> Path:
    nome = d.numero or Path(a.demanda).stem
    return Path(a.saida) / str(nome)


def cmd_gerar(a):
    from comprasusp.documentos.gerar import gerar_pacote
    from comprasusp.modelo import carregar

    d = carregar(a.demanda)
    arqs = gerar_pacote(d, _saida(a, d), docx=not a.sem_word, pdf=a.pdf, base=Path(a.demanda).parent)
    _mostrar_arquivos(arqs)
    print("\nAbra checagem.md primeiro: tudo que estiver ALERTA ou FALTA precisa de atenção.")


def _mostrar_arquivos(arqs: dict) -> None:
    print("Gerado:")
    for k, v in arqs.items():
        if k == "orcamentos_faltando":
            print(f"  AVISO: PDFs de orçamento não encontrados: {', '.join(v)}")
        elif k == "orcamentos_sem_pdf":
            print(f"  AVISO: {v} orçamento(s) sem PDF no YAML (campo `arquivo`); o anexo VI leva só a tabela.")
        else:
            print(f"  {k:12s} {v}")


def cmd_pacote(a):
    """Fluxo inteiro da demanda, na ordem do processo. Para só se houver FALTA ou risco ALTO."""
    from comprasusp import riscos
    from comprasusp.codigos.conferir import conferir_item
    from comprasusp.documentos.checagem import checar
    from comprasusp.documentos.gerar import gerar_pacote
    from comprasusp.especificacao.verificador import resumo, verificar
    from comprasusp.modelo import carregar

    d = carregar(a.demanda)
    pasta = _saida(a, d)
    cat = _catalogo()
    print(f"== 1/5 Códigos ({'Compras.gov + catálogo' if a.online else 'catálogo local'}) ==")
    api = None
    if a.online:
        from comprasusp.comprasgov_api import ComprasGov
        api = ComprasGov()
    for n, it in enumerate(d.itens, 1):
        print(f"  Item {n}: {it.descricao[:70]}")
        for ach in conferir_item(it, catalogo=cat, api=api):
            print("    ", ach)

    print("\n== 2/5 Descrição ==")
    for n, it in enumerate(d.itens, 1):
        print(f"  Item {n}: {resumo(verificar(it.descricao, it.requisitos, tipo_bem=it.tipo_bem))}")

    print("\n== 3/5 Documentos, planilha e PDFs ==")
    base = Path(a.demanda).parent
    try:
        arqs = gerar_pacote(d, pasta, catalogo=cat, pdf=not a.sem_pdf, base=base)
    except RuntimeError as e:  # nenhum navegador para imprimir o PDF
        print(f"  PDFs não gerados ({e}). Gerando só Word e markdown.")
        arqs = gerar_pacote(d, pasta, catalogo=cat, base=base)
    _mostrar_arquivos(arqs)

    print("\n== 4/5 Checagem e lições dos erros ==")
    contagem: dict[str, int] = {}
    for linha in checar(d, catalogo=cat):
        contagem[linha.status] = contagem.get(linha.status, 0) + 1
    print("  Checagem:", ", ".join(f"{k} {v}" for k, v in sorted(contagem.items())))
    rs = riscos.avaliar(d, cat)
    altos = [r for r in rs if r.nivel == "ALTO"]
    print(f"  Lições dos erros: {len(rs)} alerta(s), {len(altos)} ALTO")
    print(f"  Detalhes em {pasta / 'checagem.md'}")
    bloqueia = bool(contagem.get("FALTA") or altos)

    print("\n== 5/5 Mercúrio ==")
    if not a.mercurio:
        print("  Depois de revisar, rode (o robô acha TRP.pdf e anexo-VI.pdf sozinho):")
        print(f"    comprasusp mercurio preencher {a.demanda}")
        return
    if bloqueia and not a.forcar and not a.simular:
        sys.exit("  Parado: há FALTA ou risco ALTO. Corrija o YAML ou use --forcar.")
    from comprasusp.mercurio import robo
    res = robo.preencher(d, trp_pdf=_existe(arqs.get("trp_pdf")), anexo_vi_pdf=_existe(arqs.get("anexo_vi")),
                         simular=a.simular)
    robo.imprimir_resultado(res)


def _existe(p):
    return str(p) if p and Path(p).exists() else None


def cmd_checar(a):
    from comprasusp.documentos.checagem import checar, relatorio_md
    from comprasusp.documentos.gerar import completar_textos
    from comprasusp.modelo import carregar
    from comprasusp.precos.memorial import gerar_memorial

    d = carregar(a.demanda)
    gerar_memorial(d)
    d.textos = completar_textos(d)
    print(relatorio_md(checar(d)))
    from comprasusp import riscos
    print()
    print(riscos.relatorio_md(riscos.avaliar(d, _catalogo())))


def _catalogo():
    from comprasusp.codigos.busca import carregar_catalogo

    try:
        return carregar_catalogo()
    except Exception:
        return []


def cmd_licoes(a):
    from comprasusp import riscos
    from comprasusp.modelo import carregar
    from comprasusp.precos.memorial import gerar_memorial

    d = carregar(a.demanda)
    gerar_memorial(d)
    rs = riscos.avaliar(d, _catalogo())
    print(riscos.relatorio_md(rs))
    if any(r.nivel == "ALTO" for r in rs):
        sys.exit(1)


def cmd_mercurio(a):
    from comprasusp.mercurio import robo

    if a.acao == "gravar":
        robo.gravar(a.seletores)
        return
    if not a.demanda:
        sys.exit("Informe a demanda: comprasusp mercurio preencher entrada/minha.yaml")
    from comprasusp.modelo import carregar
    from comprasusp.precos.memorial import gerar_memorial

    d = carregar(a.demanda)
    gerar_memorial(d)
    pasta = Path(a.saida) / str(d.numero or Path(a.demanda).stem)
    a.trp_pdf = a.trp_pdf or _existe(pasta / "TRP.pdf")
    a.anexo_vi = a.anexo_vi or _existe(pasta / "anexo-VI.pdf")
    if a.trp_pdf or a.anexo_vi:
        print(f"Anexos: TRP {a.trp_pdf or '—'} | inciso VI {a.anexo_vi or '—'}")
    res = robo.preencher(d, trp_pdf=a.trp_pdf, seletores=a.seletores, simular=a.simular, anexo_vi_pdf=a.anexo_vi)
    robo.imprimir_resultado(res)


def main(argv=None):
    _utf8()
    p = argparse.ArgumentParser(prog="comprasusp", description="Ferramentas para demandas de compra do PME (Mercúrio).")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("importar-dossies", help="lê PDFs de demandas antigas e monta o catálogo de códigos")
    s.add_argument("pasta", help="pasta com os PDFs (baixados do Drive)")
    s.add_argument("--saida", default=str(RAIZ / "dados" / "catalogo_usado.csv"))
    s.set_defaults(f=cmd_importar)

    s = sub.add_parser("auditar-dossies", help="procura erros em dossiês já enviados (valor, extenso, tipo de bem)")
    s.add_argument("pasta")
    s.add_argument("--saida", help="grava o relatório em markdown")
    s.set_defaults(f=cmd_auditar)

    s = sub.add_parser("reaproveitar", help="cria uma demanda nova a partir do PDF de uma compra anterior")
    s.add_argument("pdf")
    s.add_argument("--saida", help="arquivo YAML de saída (padrão: entrada/repetir-<numero>.yaml)")
    s.add_argument("--sem-textos", action="store_true", help="não copia os textos do ETP antigo")
    s.set_defaults(f=cmd_reaproveitar)

    s = sub.add_parser("buscar-codigo", help="procura códigos para um item")
    s.add_argument("texto", help='ex.: "pilha alcalina 9v"')
    s.add_argument("--offline", action="store_true", help="só o catálogo local, sem internet")
    s.add_argument("--detalhes", action="store_true", help="mostra as características de cada candidato")
    s.set_defaults(f=cmd_buscar)

    s = sub.add_parser("conferir-codigos", help="confere os códigos dos itens de uma demanda")
    s.add_argument("demanda")
    s.add_argument("--offline", action="store_true")
    s.set_defaults(f=cmd_conferir)

    s = sub.add_parser("verificar-descricao", help="aponta descrição genérica ou restritiva")
    s.add_argument("demanda", help="arquivo .yaml da demanda ou um texto entre aspas")
    s.set_defaults(f=cmd_verificar)

    s = sub.add_parser("pesquisar-precos", help="compara com preços públicos (Compras.gov)")
    s.add_argument("demanda")
    s.add_argument("--meses", type=int, default=12)
    s.set_defaults(f=cmd_precos)

    s = sub.add_parser("memorial", help="calcula preço estimado a partir dos orçamentos")
    s.add_argument("demanda")
    s.add_argument("--margem", type=float, default=0.30, help="margem sobre orçamento de varejo (padrão 0.30)")
    s.add_argument("--criterio", choices=["media", "mediana", "menor"], default="media")
    s.add_argument("--gravar", action="store_true", help="grava preco_estimado no YAML")
    s.set_defaults(f=cmd_memorial)

    s = sub.add_parser("gerar", help="gera ETP, TRP, ARP, memorial e checagem")
    s.add_argument("demanda")
    s.add_argument("--saida", default=str(RAIZ / "saida"))
    s.add_argument("--sem-word", action="store_true", help="só markdown")
    s.add_argument("--pdf", action="store_true", help="também gera TRP.pdf, ETP.pdf, ARP.pdf e anexo-VI.pdf")
    s.set_defaults(f=cmd_gerar)

    s = sub.add_parser("pacote", help="fluxo inteiro: códigos, descrição, documentos, PDFs, checagem e robô")
    s.add_argument("demanda")
    s.add_argument("--saida", default=str(RAIZ / "saida"))
    s.add_argument("--online", action="store_true", help="confere CATMAT no Compras.gov (precisa de rede liberada)")
    s.add_argument("--sem-pdf", action="store_true", help="não gera os PDFs")
    s.add_argument("--mercurio", action="store_true", help="no fim, abre o robô do Mercúrio com os PDFs gerados")
    s.add_argument("--simular", action="store_true", help="com --mercurio: só mostra o plano, sem navegador")
    s.add_argument("--forcar", action="store_true", help="abre o robô mesmo com FALTA ou risco ALTO")
    s.set_defaults(f=cmd_pacote)

    s = sub.add_parser("checar", help="roda a checagem do pacote")
    s.add_argument("demanda")
    s.set_defaults(f=cmd_checar)

    s = sub.add_parser("licoes", help="procura padrões de compras que já deram errado (código, preço, deserta)")
    s.add_argument("demanda")
    s.set_defaults(f=cmd_licoes)

    s = sub.add_parser("mercurio", help="robô assistido do Mercúrio (Playwright)")
    s.add_argument("acao", choices=["preencher", "gravar"])
    s.add_argument("demanda", nargs="?")
    s.add_argument("--trp-pdf", help="PDF do TRP para anexar")
    s.add_argument("--anexo-vi", help="PDF do anexo do inciso VI do ETP (tabela-resumo + orçamentos)")
    s.add_argument("--seletores", help="outro arquivo de seletores (padrão: comprasusp/mercurio/seletores.yaml)")
    s.add_argument("--simular", action="store_true", help="mostra o que faria, sem abrir o navegador")
    s.add_argument("--saida", default=str(RAIZ / "saida"), help="onde procurar TRP.pdf e anexo-VI.pdf gerados")
    s.set_defaults(f=cmd_mercurio)

    a = p.parse_args(argv)
    a.f(a)


if __name__ == "__main__":
    main()
