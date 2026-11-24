---
description: Escreve a especificação de um item no ponto certo (nem genérica, nem restritiva)
argument-hint: "<arquivo yaml> [nº do item]"
---
Leia `$ARGUMENTS` (arquivo e, opcionalmente, número do item) e `instrucoes/trp.md` (regras do item 2).

1. Rode `comprasusp verificar-descricao <arquivo>` e leia os apontamentos.
2. Reescreva `requisitos` do item para que:
   - cada requisito tenha um motivo de uso (se não dá para explicar por que o laboratório precisa, corte);
   - medidas usem mínimo/máximo/faixa, salvo quando o valor exato é essencial (diga por quê);
   - não haja marca, modelo, part number ou combinação que só um fabricante atenda;
   - haja o mínimo para não chegar produto ruim: material, capacidade/desempenho, norma (INMETRO, ABNT, CONAMA), garantia para permanentes, o que acompanha.
3. Compare com as características dos itens parecidos do catálogo (`comprasusp buscar-codigo ... --detalhes`): o texto do catálogo é o que o fornecedor vê.
4. Mostre antes/depois e grave no YAML só depois de mostrar.
