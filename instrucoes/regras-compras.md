# Checagem antes do envio

Rode esta lista sobre o pacote inteiro (ETP, ARP, TRP, memorial e aba Itens). Para cada linha, responda OK, ALERTA ou FALTA, com uma frase.

## Consistência

1. Objeto, quantidades e unidades iguais no TRP (itens 1, 3 e 4), no ETP (incisos IV e V) e na aba Itens.
2. Valor total igual no ETP (inciso VI), no memorial e no cabeçalho do Mercúrio.
3. Valor por extenso bate com o número.
4. Especificação técnica igual no ETP e no TRP (tensão, capacidade, dimensões, tecnologia).
5. Tipo de bem (consumo ou permanente) coerente com o objeto e com o item de despesa.
6. DFD citado no inciso IX igual ao do cabeçalho, ou justificativa fora do PCA presente.
7. Verba citada igual no ETP, no TRP e na finalidade da demanda.

## Regras de Compras

8. Sem marca, modelo ou combinação de requisitos que só um fabricante atende. Se houver marca, há justificativa técnica e "ou equivalente".
9. Cada requisito do item 2 do TRP tem motivo de uso.
10. Três orçamentos por item, com data dos últimos três meses e frete.
11. Nenhum orçamento de marketplace (Shopee, Mercado Livre).
12. Códigos do item (Cód. Mat., Cód. Bem e Compras.gov) preenchidos e coerentes com a descrição e o preço.
13. Incisos obrigatórios do ETP (I, IV, VI e VIII) preenchidos. Os demais com conteúdo ou "Não se aplica" justificado.

## Qualidade do texto

14. O inciso I cita o uso concreto (sala, laboratório, disciplina ou atividade).
15. Nenhum inciso ficou genérico a ponto de servir para qualquer compra.

## Lições dos erros (dossiês fracassados, desertos e cancelados de 2026)

16. As características do código (Cód.Bem/CATMAT) descrevem o MESMO produto do item 2 do TRP: mesma forma de montagem, mesmo princípio de funcionamento, mesma potência/capacidade. (60560, 168, 14525, 84833)
17. Nenhum orçamento está mais de 30% abaixo dos outros, e o maior não passa de 1,5 vez o menor sem explicação. (84833)
18. Os orçamentos são do mesmo produto, ou de produtos que atendem o mesmo TRP. (70913, 67360)
19. Item de poucos reais ou demanda de baixo valor: perguntar a Compras se o caminho é adiantamento. (96610, 131114, 9750)
20. Produto inflamável, pesticida ou com mercúrio: confirmar fornecedor habilitado e separar em demanda própria. (131386, 96610, 168)
21. Sem termos de artigo de luxo ("gamer", "RGB", "top de linha"). (61639)
22. O ETP não cita objeto de outra demanda (texto reaproveitado). (70913)

O comando `comprasusp licoes` confere as regras 16 a 22 e mostra o caso real de cada alerta.

Esta lista deve crescer com os motivos reais de devolução. Cada e-mail de correção de Compras vira uma linha nova.
