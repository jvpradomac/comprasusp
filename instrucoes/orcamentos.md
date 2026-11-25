# Orçamentos e memorial de cálculo

Alimenta o inciso VI do ETP e o anexo "Anexo para o elemento VI".

## Regras

- **Três orçamentos por item**, coletados nos últimos três meses, com frete.
- **Fontes aceitas:** fornecedor direto (orçamento em papel timbrado ou PDF com CNPJ e data), lojas de varejo com página impressa (Kalunga, Gimba, Amazon como vendedor) e o PNCP (contratações de outros órgãos).
- **Fontes não aceitas por enquanto:** marketplaces como Shopee e Mercado Livre.
- **Preço promocional** derruba a estimativa e deixa a licitação deserta. A prática do departamento é somar cerca de 30% ao preço de varejo. Se aplicar margem, registre no memorial.
- O código do item no Compras.gov precisa ser coerente com o preço. Compras reclama quando não casa.

- **Lição da chave de partida (84833):** orçamentos de R$ 212, R$ 450 e R$ 565 deram média de R$ 410 e o pregão fracassou. Com R$ 449, R$ 491 e R$ 617 (262154), mesmo texto, a demanda andou. Troque o orçamento destoante em vez de deixá-lo puxar a média.
- Cote o mesmo produto nos três fornecedores e registre o modelo no campo `produto` do orçamento (70913 misturou três impressoras diferentes).

## Memorial (tabela)

| Fornecedor | Item | Descrição | Valor unitário | Qtd. | Total | Frete | Total + frete |
| --- | --- | --- | --- | --- | --- | --- | --- |

Depois de cada item: **média unitária** e **média total**. No fim: **valor total estimado da contratação**, que deve bater com o ETP e com o cabeçalho do Mercúrio.

## Pesquisa de preços públicos

O PNCP tem API pública de consulta. A ideia é buscar, pelo código do item, contratações recentes de outros órgãos e usar como preço de referência, com link e data. Implementado em `comprasusp/precos/pesquisa.py` (preços praticados do Compras.gov) e `comprasusp pesquisar-precos`. O padrão do memorial é a média, como o PME já faz; `--criterio mediana` reduz o peso de um orçamento fora da curva.
