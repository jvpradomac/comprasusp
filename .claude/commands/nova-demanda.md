---
description: Monta o YAML de uma demanda nova a partir do que a pessoa contar (conversa guiada)
argument-hint: "[apelido da demanda]"
---
Você vai montar `entrada/$ARGUMENTS.yaml` no formato de `exemplos/demanda-exemplo.yaml`.

1. Pergunte, em uma mensagem só, o que faltar entre os campos obrigatórios: DFD (ou justificativa fora do PCA), verba, local de uso (sala/laboratório), necessidade (o problema real, quem usa, com que frequência), e para cada item: o que é, quantidade, unidade, consumo ou permanente, requisitos mínimos e os orçamentos (fornecedor, preço, frete, data, fonte).
2. Nunca invente DFD, código, preço, número USP ou nome. Deixe `null` e diga o que falta.
3. Para cada item, rode `comprasusp buscar-codigo "<descrição curta>"` e preencha `codigos:` com o candidato que melhor bate. Explique em uma frase por que escolheu (ex.: "mesma combinação usada na demanda 202600131530").
4. Rode `comprasusp verificar-descricao entrada/$ARGUMENTS.yaml` e ajuste `requisitos` (sem marca, com mínimo/máximo, com motivo de uso).
5. Salve o arquivo e mostre um resumo: itens, códigos escolhidos, o que ainda falta.
