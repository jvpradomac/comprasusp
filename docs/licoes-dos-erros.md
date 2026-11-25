# Lições dos erros

O responsável pelas compras do PME organizou no Drive os dossiês de 2026 com um exemplo de cada caso. Dos 54 dossiês, **13 itens fracassaram, 8 foram cancelados, 3 ficaram desertos e 1 foi revogado**. Este documento resume o que deu errado e como o `comprasusp` passou a avisar. A tabela completa, caso a caso, está em [`dados/licoes_erros.csv`](../dados/licoes_erros.csv).

> Princípio combinado na reunião: "é melhor ensinar a não errar do que a acertar".

## Os 9 padrões

| # | Padrão | O que acontece | Caso real | Como o comprasusp avisa |
|---|---|---|---|---|
| 1 | **Código descreve outro produto** | O fornecedor oferta o que está no código, não o que está no TRP. Pregão fracassa ou chega outra coisa | 60560 suporte de parede com código de pedestal de chão; 168 barômetro de mercúrio com código de medidor digital; 14525 forno de fusão com código de mufla | `CODIGO_X_PEDIDO` compara características do código com a descrição e o item 2 do TRP |
| 2 | **Medida do código diferente da pedida** | Mesmo problema, mais sutil | 84833 chave de partida de 2 CV com código de 4 CV | `NUMERO_X_CODIGO` (CV, kW, kg, polegadas, litros, Ah, rpm, ppm) |
| 3 | **Orçamento destoante** | Um preço muito baixo puxa a média; ninguém consegue vender por aquele valor | 84833: R$ 212 x R$ 450 x R$ 565, fracassou. Refeita (262154) com R$ 449 a R$ 617 | `PRECO_DISPERSO`: avisa se um orçamento está 30% abaixo dos outros ou se o maior passa de 1,5x o menor |
| 4 | **Orçamentos de produtos diferentes** | A média mistura produtos que não atendem o mesmo TRP | 70913 impressora: 3 modelos, R$ 1.892 a R$ 4.409 | `PRODUTOS_DIFERENTES` (campo `produto` em cada orçamento) |
| 5 | **Item de poucos reais em pregão** | Não vale a pena para o fornecedor participar | 96610 lixas e trinchas: 10 fracassados; 131114 pilhas e 9750 bateria, refeitas por adiantamento | `BAIXO_VALOR`: sugere perguntar a Compras sobre adiantamento |
| 6 | **Produto controlado** | Exige licença, registro ou transporte especial | 131386 querosene e cupinicida desertos; 96610 thinner deserto | `PRODUTO_CONTROLADO` |
| 7 | **Artigo de luxo** | Vedado pelo art. 20 da Lei 14.133 | 61639 mouse gamer RGB cancelado | `LUXO` |
| 8 | **Texto copiado de outra demanda** | Mostra descuido e gera devolução | 70913 impressora com ETP falando de "monitor" | `COPIA_E_COLA` |
| 9 | **Tipo de bem x item de despesa** | TRP "Permanente" com despesa de consumo | 84833 e 262154 | `TIPO_BEM` |

## "Produto bom, escrita ruim"

O exemplo mais claro é a chave de partida. O produto e o TRP estavam certos (a demanda refeita, 262154, usou **o mesmo texto**). O que mudou foi o preço: tirar o orçamento de R$ 212 subiu a média de R$ 410,71 para R$ 523,64. Ou seja, a "escrita da compra" inclui o código e o preço, não só a descrição.

## Quanto a checagem pega

Rodando as regras novas sobre os PDFs dos dossiês (`comprasusp auditar-dossies <pasta>`), sem os orçamentos:

- Pega 6 das 12 demandas que deram errado só olhando código e texto (14525, 168, 84833, 61639, 131386, 60560).
- As outras dependem do preço (96610, 131114, 9750, 69060) ou de informação que não está no PDF. Para essas, as regras de preço e valor rodam na demanda nova, onde os orçamentos estão no YAML.
- Também acusa 3 demandas concluídas para conferir (17311, 131530, 382034): é alerta, não proibição.

## Como usar

```
comprasusp licoes entrada\minha-demanda.yaml
```

O relatório também sai no fim de `checar` e dentro de `checagem.md` gerado por `gerar`. Cada alerta traz o motivo, a sugestão e o caso real que o motivou.
