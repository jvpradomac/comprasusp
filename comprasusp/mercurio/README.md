# Robô do Mercúrio

## O que ele faz

Pega o que já está pronto no YAML da demanda (finalidade, códigos, quantidades, preço, os 13 incisos do ETP, o PDF do TRP) e digita nos campos do Mercúrio, **com a pessoa logada e olhando**. Para cada campo ele mostra o texto e pergunta se pode preencher.

## O que ele NUNCA faz

- Não pede, não vê e não guarda senha. O login é feito pela pessoa, na janela do navegador, como sempre.
- Não clica em encaminhar, enviar, autorizar, assinar, aprovar ou excluir. Mesmo que alguém configure errado, existe uma trava no código (`textos_proibidos` em `seletores.yaml` e teste automático).
- Não roda sozinho de madrugada. Sem a pessoa apertando Enter, nada acontece.

## De onde vieram os seletores

Do documento "Demandas no Sistema Mercúrio - Breve Explicação" do PME, que mostra cada tela da demanda 35921 (Condensador). O robô procura cada campo **pelo texto que aparece na tela** ("Finalidade:", "Código Compras Gov:", "VI - Estimativa do valor..."), não por um código interno do HTML. Assim:

- qualquer pessoa confere o mapa olhando a tela (está tudo em `seletores.yaml`);
- se um campo não for achado, o robô **não trava**: mostra o texto pronto e segue;
- foi testado numa cópia das telas (`tests/fixtures/mercurio_telas.html`), com as mesmas abas e rótulos.

### O que ele faz em cada aba

| Aba | O robô faz | A pessoa faz |
|---|---|---|
| Demanda | Escolhe Unidade de Despesa (3 - EP), Centro de Despesa (PME), Contratação Futura PNCP (pela DFD), Endereço e escreve a Finalidade. Clica em Salvar | Confere. **Nunca** usa "Ação / Encaminhar Demanda" pelo robô |
| Itens | Para cada item, pede para a pessoa abrir o item e preenche Código Compras Gov, Quantidade, Preço Unitário Estimado, Especificação do Item e "Utilizado o catálogo eletrônico? Sim" | Código do Material e Código do Bem são caixas cinzas com busca pelo botão "...": o robô mostra o código conferido e a pessoa busca |
| ETP | Escreve os 13 incisos, cada um no seu campo, e anexa o PDF do inciso VI (tabela + orçamentos) | Revisa o texto |
| ARP | Mostra quais riscos escolher (tipo, probabilidade, impacto, mitigação, solução) | Escolhe nas listas do Mercúrio |
| TRP | Escreve "Em anexo." em Observações e anexa o PDF do TRP | Envia para assinatura |

### Se algo não for achado

Rode `scripts\comprasusp.bat mercurio gravar`, faça login, clique em "Record" no Playwright Inspector e clique no campo. Mande o que aparecer para o Claude ou ajuste o rótulo em `seletores.yaml`.

## Usar

```
scripts\comprasusp.bat pacote entrada\minha-demanda.yaml                          (gera TRP.pdf e anexo-VI.pdf)
scripts\comprasusp.bat mercurio preencher entrada\minha-demanda.yaml --simular    (só mostra o plano)
scripts\comprasusp.bat mercurio preencher entrada\minha-demanda.yaml              (acha os PDFs em saida\ sozinho)
```

`--trp-pdf` e `--anexo-vi` continuam valendo para usar outros arquivos.

## Em que computador roda

Em qualquer Windows com o repositório instalado ([INSTALACAO.md](../../INSTALACAO.md)). O navegador do robô guarda a sessão em `%USERPROFILE%\.comprasusp
avegador`; em computador novo, a pessoa só faz login de novo. Precisa de um perfil no Mercúrio com acesso às demandas do PME.

Respostas em cada campo: `s` preenche, `n` pula, `p` pausa para você mexer na tela.
