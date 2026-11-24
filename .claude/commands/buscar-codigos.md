---
description: Encontra e confere os códigos (CATMAT, Cód.Mat., Cód.Bem, classe, item de despesa) de um item
argument-hint: "<descrição do item>"
---
Item: $ARGUMENTS

1. Rode `comprasusp buscar-codigo "$ARGUMENTS" --detalhes`. Se der erro de rede no Compras.gov, siga só com o catálogo local e avise.
2. Analise os candidatos como um servidor de compras experiente:
   - Prefira combinações do catálogo do PME (já passaram por Compras), desde que as características batam com o item (tensão, tamanho, material, capacidade).
   - Confira se o item de despesa combina com o tipo de bem: 339030xx consumo, 4490xxxx permanente, 3390(36/39)xx serviço.
   - Se o CATMAT do Compras.gov tiver um PDM mais específico que o do catálogo local, aponte.
3. Responda com uma tabela curta: candidato recomendado, alternativa, e o motivo. Diga claramente quando nenhum candidato serve e o que procurar no catálogo da USP (Cód.Mat./Cód.Bem) manualmente.
4. Nunca afirme que um código está certo sem ter visto ele numa das fontes.
