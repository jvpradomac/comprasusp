---
description: Compara orçamentos e estimativa com preços públicos e ajusta o memorial
argument-hint: "<arquivo yaml>"
---
1. Rode `comprasusp pesquisar-precos $ARGUMENTS` e `comprasusp memorial $ARGUMENTS`.
2. Explique cada alerta em linguagem simples (SOBREPRECO, RISCO_DESERTA, POUCOS_ORCAMENTOS, FONTE_PROIBIDA, ORCAMENTO_VELHO).
3. Se a estimativa estiver muito abaixo da mediana pública, sugira aplicar a margem de varejo (padrão 30%, `instrucoes/orcamentos.md`) ou buscar orçamento de fornecedor. Se muito acima, verifique se a especificação é maior que a dos registros públicos.
4. Só grave `preco_estimado` (`comprasusp memorial $ARGUMENTS --gravar`) depois que a pessoa concordar.
