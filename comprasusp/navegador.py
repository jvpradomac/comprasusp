"""Escolhe o navegador que o Playwright vai usar, sem baixar nada quando possível.

Ordem:
  1. COMPRASUSP_CHROMIUM: caminho de um executável (Chrome, Edge ou Chromium).
  2. COMPRASUSP_CANAL: "msedge" ou "chrome" (navegador já instalado).
  3. Edge instalado (vem em todo Windows) e depois Chrome.
  4. Chromium baixado pelo Playwright (`python -m playwright install chromium`).

Assim o mesmo código roda no notebook do PME, na máquina de um aluno e no CI.
"""
from __future__ import annotations

import os


def opcoes_lancamento() -> list[dict]:
    """Lista de kwargs para tentar em `chromium.launch(...)`, na ordem de preferência."""
    tentativas: list[dict] = []
    exe = os.environ.get("COMPRASUSP_CHROMIUM")
    if exe:
        tentativas.append({"executable_path": exe})
    canal = os.environ.get("COMPRASUSP_CANAL")
    if canal:
        tentativas.append({"channel": canal})
    for c in ("msedge", "chrome"):
        if c != canal:
            tentativas.append({"channel": c})
    tentativas.append({})  # Chromium do Playwright
    return tentativas


def lancar(chromium, **kw):
    """Abre um navegador com a primeira opção que funcionar. Levanta o último erro se nenhuma der."""
    erro = None
    for op in opcoes_lancamento():
        try:
            return chromium.launch(**op, **kw)
        except Exception as e:  # navegador não instalado nessa opção
            erro = e
    raise RuntimeError(f"Nenhum navegador disponível para o Playwright: {erro}")


def lancar_persistente(chromium, pasta: str, **kw):
    erro = None
    for op in opcoes_lancamento():
        try:
            return chromium.launch_persistent_context(pasta, **op, **kw)
        except Exception as e:
            erro = e
    raise RuntimeError(f"Nenhum navegador disponível para o Playwright: {erro}")
