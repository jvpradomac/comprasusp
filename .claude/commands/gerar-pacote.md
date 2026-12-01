---
description: Redige ETP, TRP e ARP e gera o pacote completo com checagem
argument-hint: "<arquivo yaml>"
---
1. Leia `$ARGUMENTS`, `CLAUDE.md` e `instrucoes/trp.md`, `etp.md`, `arp.md`, `orcamentos.md`.
2. Redija em `textos:` do YAML, nesta ordem: TRP (campos 1, 2, 6, 12), ETP (I a XIII, exceto o que o gerador completa: V, VI, IX), ARP (1 a 3 riscos). Use os fatos da demanda (sala, uso, quantidade). Não repita o valor por extenso: o gerador escreve.
3. Rode `comprasusp pacote $ARGUMENTS`. Se algum orçamento estiver sem `arquivo` (PDF), avise: o anexo VI sai só com a tabela.
4. Abra `saida/<demanda>/checagem.md`. Corrija o que estiver ALERTA/FALTA e gere de novo. Para os itens MANUAL (9 e 15), faça você a revisão e diga o resultado.
5. Entregue: caminho dos arquivos (TRP.pdf, anexo-VI.pdf, orcamentos.xlsx), resumo da checagem e o que a pessoa precisa revisar antes de assinar. Termine com o comando do robô: `comprasusp mercurio preencher $ARGUMENTS`.
