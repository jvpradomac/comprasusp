---
description: Prepara e acompanha o preenchimento do Mercúrio pelo robô Playwright
argument-hint: "<arquivo yaml>"
---
1. Confirme que o pacote foi gerado e a checagem não tem FALTA.
2. Rode `comprasusp mercurio preencher $ARGUMENTS --simular` e mostre quais campos o robô preenche e quais ficam para colar à mão (seletores TODO).
3. Explique à pessoa: ela mesma roda `comprasusp mercurio preencher $ARGUMENTS` no computador do PME, faz login com a Senha Única dela na janela que abrir e confirma cada campo. Você nunca recebe a senha e o robô nunca encaminha.
4. Se faltarem seletores, oriente o `comprasusp mercurio gravar` (veja `comprasusp/mercurio/README.md`) e, com o que for gravado, atualize `comprasusp/mercurio/seletores.yaml`.
