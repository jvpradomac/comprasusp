# Instalação no computador do PME

O comprasusp roda no computador do próprio PME, no Windows. Não roda na máquina de aluno, e não precisa de servidor.

## O que precisa

| Programa | Para quê | Onde |
| --- | --- | --- |
| Python 3.11 ou mais novo | roda os scripts | python.org/downloads (marque **Add python.exe to PATH**) |
| Git | baixa e atualiza o repositório | git-scm.com |
| Microsoft Edge | o robô do Mercúrio usa ele | já vem no Windows |
| Claude Code ou app do Claude (opcional) | redigir textos, usar os comandos `/` | claude.ai/download |

Se o computador é administrado pela Seção de Informática, peça a instalação do Python e do Git. Nenhum dos dois precisa de senha de sistema da USP.

## Passo a passo

1. Abra o **Prompt de Comando** e baixe o repositório (repositório privado: entre com a conta do GitHub que tem acesso):
   ```
   cd %USERPROFILE%\Documents
   git clone https://github.com/jvpradomac/comprasusp.git
   cd comprasusp
   ```
2. Rode o instalador (dois cliques em `scripts\instalar-windows.bat` também funciona):
   ```
   scripts\instalar-windows.bat
   ```
   Ele cria um ambiente separado (`.venv`), instala as dependências e configura o robô para usar o Edge.
3. Teste:
   ```
   scripts\comprasusp.bat buscar-codigo "pilha alcalina 9v" --offline
   scripts\comprasusp.bat gerar exemplos\demanda-exemplo.yaml
   ```
   O segundo comando cria `saida\demanda-exemplo\` com ETP.docx, TRP.docx, ARP.docx, memorial e checagem. Para o fluxo inteiro, com PDFs e planilha: `scripts\comprasusp.bat pacote exemplos\demanda-exemplo.yaml`.

Não precisa ser o notebook do PME: qualquer Windows serve. Em cada computador novo, a pessoa faz login no Mercúrio uma vez pela janela do robô.

## Atualizar

```
cd %USERPROFILE%\Documents\comprasusp
git pull
scripts\instalar-windows.bat
```

## Atualizar o catálogo de códigos com novos dossiês

1. Baixe do Drive os PDFs das demandas concluídas para uma pasta local, por exemplo `C:\dossies`. (Não coloque os PDFs no repositório.)
2. Rode `scripts\comprasusp.bat importar-dossies C:\dossies`
3. O arquivo `dados\catalogo_usado.csv` é atualizado. Faça commit dele: assim todos ganham os códigos novos.

## Problemas comuns

- **"Compras.gov indisponível"**: a rede bloqueou `dadosabertos.compras.gov.br`. Tudo continua funcionando com o catálogo local; a pesquisa de preço fica manual. Se acontecer sempre, peça à Seção de Informática para liberar o endereço.
- **O robô não abre o Edge**: rode `set COMPRASUSP_CANAL=chrome` para usar o Chrome, ou `python -m playwright install chromium` para baixar um navegador próprio.
- **Acentos estranhos no Prompt**: rode `chcp 65001` antes.
