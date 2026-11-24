# Robô do Mercúrio

## O que ele faz

Pega o que já está pronto no YAML da demanda (finalidade, códigos, quantidades, preço, os 13 incisos do ETP, o PDF do TRP) e digita nos campos do Mercúrio, **com a pessoa logada e olhando**. Para cada campo ele mostra o texto e pergunta se pode preencher.

## O que ele NUNCA faz

- Não pede, não vê e não guarda senha. O login é feito pela pessoa, na janela do navegador, como sempre.
- Não clica em encaminhar, enviar, autorizar, assinar, aprovar ou excluir. Mesmo que alguém configure errado, existe uma trava no código (`textos_proibidos` em `seletores.yaml` e teste automático).
- Não roda sozinho de madrugada. Sem a pessoa apertando Enter, nada acontece.

## Por que ainda tem TODO

Ainda não vimos as telas do Mercúrio por dentro. O robô precisa saber o "endereço" de cada campo (o seletor). Enquanto um seletor está `null` em `seletores.yaml`, o robô não mexe no campo e só mostra o texto pronto para colar. Ou seja: **já dá para usar hoje**, como "cola organizada", e cada seletor configurado tira um copiar-colar.

## Como descobrir os seletores (15 minutos, uma vez)

Quem tem perfil no Mercúrio roda no computador do PME:

```
scripts\comprasusp.bat mercurio gravar
```

1. Abre o Edge com um perfil próprio do comprasusp. Faça login normalmente.
2. Abra uma demanda em rascunho (ou crie uma de teste e não encaminhe).
3. Volte ao Prompt e aperte Enter. Abre o **Playwright Inspector**.
4. No Inspector, clique em **Record**. A senha não é gravada porque o login já foi feito antes.
5. Clique em cada aba e em cada campo: Folha de Rosto, Itens, ETP (incisos I a XIII), TRP (anexo), ARP. Pode digitar "teste" nos campos.
6. O Inspector mostra o código, com linhas como `page.locator("#txtInciso1").fill("teste")`. Copie tudo e mande para o Claude (ou cole direto em `seletores.yaml`, trocando os `null`).
7. Feche o Inspector. **Não salve nem encaminhe a demanda de teste**, ou apague o que digitou.

Alternativa: prints das telas com o "Inspecionar elemento" (F12) aberto sobre cada campo também servem.

## Usar

```
scripts\comprasusp.bat mercurio preencher entrada\minha-demanda.yaml --simular      (só mostra o plano)
scripts\comprasusp.bat mercurio preencher entrada\minha-demanda.yaml --trp-pdf saida\minha-demanda\TRP.pdf
```

Respostas em cada campo: `s` preenche, `n` pula, `p` pausa para você mexer na tela.
