# dados/

`catalogo_usado.csv` é a "memória de códigos" do PME: uma linha por item de demanda já concluída, com a combinação de códigos que foi aceita (CATMAT, Cód.Mat., Cód.Bem, classe, Cód.Contabiliza, item de despesa), unidade, preço unitário e a descrição/características do catálogo.

- Gerado por `comprasusp importar-dossies <pasta com PDFs>`. Os PDFs ficam no Drive; só o CSV vem para cá.
- Não tem nome, nº USP, e-mail ou telefone: o leitor descarta essas partes.
- Versão inicial: 49 dossiês do Drive "Demandas PCA 2026", 98 itens (64 consumo, 29 permanente, 5 serviço).
- Achado útil: o mesmo tipo de item às vezes aparece com item de despesa diferente (ex.: inversor de frequência com 33903050 e com 44905234). A conferência de códigos avisa quando isso acontece.
