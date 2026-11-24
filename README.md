# ComprasUSP

Automação da elaboração de demandas de compra do PME (Escola Politécnica da USP) com o Claude.

O foco da primeira fase é gerar, a partir de uma demanda, os três documentos que o Mercúrio exige (ETP, ARP e TRP) e o memorial de orçamentos, prontos para revisão humana. O lançamento no Mercúrio vem depois.

## Estrutura

| Pasta | O que tem |
| --- | --- |
| `CLAUDE.md` | Como o Claude deve trabalhar neste repositório |
| `instrucoes/` | Um bloco de instruções por documento (ETP, ARP, TRP), mais regras de Compras e de orçamento |
| `entrada/` | Modelo da ficha de entrada de uma demanda |
| `exemplos/` | Índice dos dossiês de exemplo e de benchmark (os PDFs ficam no Drive) |

## Regras de segurança

- Nenhuma senha (Senha Única, Mercúrio, Compras.gov) entra neste repositório, em prompts ou em arquivos.
- Nenhum dado de aluno entra na conta do Claude.
- PDFs, planilhas e documentos assinados ficam no Drive da USP. Aqui ficam só instruções, código e trechos de exemplo.
- Todo documento gerado é rascunho. Só vira oficial depois de revisado e assinado no USPAssina por quem responde por ele.

## Como usar (fase 1)

1. Preencha uma cópia de `entrada/modelo-demanda.md` com os dados da demanda.
2. Peça ao Claude: "Gere o pacote da demanda a partir de `entrada/<arquivo>.md`".
3. Revise os rascunhos, ajuste e siga o fluxo normal no Mercúrio.
