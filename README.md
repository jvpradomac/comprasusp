# ComprasUSP

Ferramentas para montar demandas de compra do Departamento de Engenharia Mecânica (PME, Poli-USP) no Mercúrio com menos retrabalho: achar os códigos certos, escrever a descrição no ponto, estimar o preço sem pagar caro nem ficar deserta, gerar ETP, TRP e ARP coerentes entre si e preencher o Mercúrio com um robô que a pessoa acompanha.

> Estado: **MVP com fluxo completo**. Da ficha da demanda até os PDFs anexáveis sai com um comando (`comprasusp pacote`), e tudo tem teste (56 testes, inclusive o robô numa cópia das telas do Mercúrio, rodando no Edge). Falta a primeira rodada no Mercúrio de verdade, com alguém do PME logado (veja [o robô](comprasusp/mercurio/README.md)).

## O processo e onde cada parte ajuda

A reunião descreveu o caminho de uma compra assim. Ao lado, o que o repositório faz em cada etapa.

| Etapa (como é hoje) | Dor apontada na reunião | O que o comprasusp faz | Comando |
| --- | --- | --- | --- |
| 1. Entender o pedido do docente | Informação chega solta; muita compra se repete todo ano | Ficha da demanda em YAML, montada em conversa com o Claude, ou criada a partir do PDF da compra anterior (itens, códigos e textos do ETP) | `/nova-demanda`, `reaproveitar` |
| 2. Achar os códigos (CATMAT, Cód.Mat., Cód.Bem, classe, despesa) | **A parte mais difícil.** Vários códigos que precisam bater | Busca no catálogo do PME (98 itens já aceitos, tirados de 49 dossiês) e no Compras.gov | `buscar-codigo` |
| 3. Conferir se os códigos batem | Erro só aparece quando Compras devolve | Confere tipo de bem x item de despesa, combinação já usada, unidade, CATMAT ativo | `conferir-codigos` |
| 4. Escrever a descrição | Genérica = material ruim; restritiva = deserta ou direcionada | Verificador aponta marca, termo vago, medida exata sem tolerância, falta de norma; Claude reescreve | `verificar-descricao`, `/especificar-item` |
| 5. Orçamentos e preço | 3 orçamentos com frete, +30% sobre varejo, sem Shopee/ML | Memorial automático com frete e margem; compara com preços que o governo pagou | `memorial`, `pesquisar-precos` |
| 6. ETP, TRP, ARP | Texto genérico, valores divergentes, extenso errado, tipo de bem trocado | Claude redige pelos blocos de `instrucoes/`; o código preenche valores, extenso, quantidades e tipo de bem. Sai em Word e em **PDF pronto para anexar** (TRP.pdf, anexo-VI.pdf com tabela + PDFs dos orçamentos) e a **planilha de orçamentos no formato do PME** | `gerar --pdf`, `/gerar-pacote` |
| 7. Revisão | Ninguém revisa antes de Compras | Checagem de 15 regras + "advogado do diabo". A mesma lógica audita dossiês antigos | `checar`, `/advogado-do-diabo`, `auditar-dossies` |
| 7b. Aprender com os erros | Compras fracassadas, desertas e canceladas | 9 padrões tirados dos dossiês que deram errado: código de outro produto, orçamento destoante, item de baixo valor, produto controlado, luxo, copia-e-cola ([detalhes](docs/licoes-dos-erros.md)) | `licoes` |
| 8. Lançar no Mercúrio | Copiar e colar campo a campo | Robô Playwright digita com a pessoa logada, anexa os PDFs gerados sozinho; nunca encaminha | `mercurio preencher` |
| Tudo junto | Cada etapa era um comando | Códigos, descrição, documentos, PDFs, checagem e lições em sequência; com `--mercurio`, abre o robô no fim (para se houver FALTA ou risco ALTO) | `pacote` |

## Como as peças se encaixam

```
 PDFs antigos (Drive) ──importar-dossies──► dados/catalogo_usado.csv ─┐
                                                                     │
 Conversa com o Claude ──/nova-demanda──► entrada/minha.yaml ◄───────┤ buscar-codigo / conferir-codigos
                                               │                     │
                         verificar-descricao ◄─┤                     └─ Compras.gov (CATMAT, preços)
                         memorial / precos   ◄─┤
                                               ▼
                       /gerar-pacote ──► saida/minha/ ETP/TRP/ARP (.docx e .pdf) anexo-VI.pdf orcamentos.xlsx checagem.md
                                               │
                                     mercurio preencher (pessoa logada) ──► Mercúrio (rascunho)
```

O arquivo YAML da demanda é o centro: todos os comandos leem e escrevem nele. Um exemplo completo e comentado está em [`exemplos/demanda-exemplo.yaml`](exemplos/demanda-exemplo.yaml).

## O que a auditoria achou nos dossiês reais

Rodando `auditar-dossies` nos 49 dossiês do Drive (leva segundos), 26 têm pelo menos um ponto que a checagem pegaria antes do envio:

| Problema | Dossiês |
| --- | --- |
| TRP marca "Bem Permanente"/"Bem de Consumo" diferente do item de despesa | 15 |
| Valor do ETP diferente do valor total do cabeçalho | 12 |
| Valor por extenso errado ou mal escrito ("setenta e dois centavos" para R$ ...,02; "novescentos"; "dois mel") | 5 |

Nenhum desses erros acontece num pacote gerado pelo comprasusp, porque esses dados são calculados a partir dos itens, não digitados.

## O que os casos que deram errado ensinaram

Dos 54 dossiês de 2026, 13 itens fracassaram, 8 foram cancelados, 3 ficaram desertos e 1 foi revogado. O erro mais comum não é a descrição: é **o código escolhido descrever outro produto** (suporte de parede com código de pedestal, barômetro de mercúrio com código de medidor digital, forno de fusão com código de mufla) e **um orçamento muito baixo puxar a média** (chave de partida: fracassou com R$ 212 x R$ 450 x R$ 565 e foi aprovada, com o mesmo texto, quando o orçamento destoante saiu). `comprasusp licoes` avisa esses padrões antes do envio. Veja [docs/licoes-dos-erros.md](docs/licoes-dos-erros.md).

## Divisão de trabalho: código x Claude x pessoa

- **Código (sem IA, sem custo):** ler PDFs, buscar e conferir códigos, contas do memorial, valor por extenso, consistência entre documentos, preencher telas. Coisas que precisam dar sempre o mesmo resultado.
- **Claude (assinatura, sem API):** escolher entre candidatos de código explicando o porquê, redigir os textos específicos da demanda, revisar como advogado do diabo. Os comandos `/` em `.claude/commands/` são os blocos de instrução combinados na reunião.
- **Pessoa:** decide, revisa, faz login, salva, encaminha e assina no USPAssina.

## Módulos

| Pasta | O que é | Explicação curta |
| --- | --- | --- |
| `comprasusp/dossie.py` | Leitor de dossiês | Extrai códigos, preço e características dos PDFs do Mercúrio. Descarta dados pessoais. |
| `comprasusp/auditoria.py` | Auditoria | Confere valor do ETP, extenso (lendo o texto de volta para número) e tipo de bem em dossiês já enviados. |
| `comprasusp/reaproveitar.py` | Compra repetida | Cria a demanda nova a partir do PDF da anterior, sem copiar preço nem DFD. |
| `comprasusp/codigos/` | Busca e conferência de códigos | `busca.py` procura parecidos; `conferir.py` diz se os códigos batem. |
| `comprasusp/comprasgov_api.py` | Cliente do Compras.gov | Catálogo CATMAT e preços praticados, API pública sem senha. |
| `comprasusp/especificacao/` | Verificador de descrição | Regras + lista de marcas (`marcas.txt`, editável). |
| `comprasusp/precos/` | Preço | `pesquisa.py` (referência pública e alertas), `memorial.py` (orçamentos, frete, margem). |
| `comprasusp/documentos/` | Documentos | `gerar.py` (Word e markdown), `pdf.py` (PDFs para anexar, sem Word), `extenso.py`, `checagem.py`. |
| `comprasusp/precos/planilha.py` | Planilha | Orçamentos em .xlsx no formato do PME, com fórmulas. |
| `comprasusp/navegador.py` | Navegador | Usa o Edge ou o Chrome já instalados; só baixa Chromium se não houver nenhum. |
| `comprasusp/mercurio/` | Robô do Mercúrio | `robo.py` + `seletores.yaml` (rótulos das telas reais). |
| `comprasusp/riscos.py` | Lições dos erros | 9 padrões de compras que fracassaram, ficaram desertas ou foram canceladas. |
| `instrucoes/` | Blocos de instrução | Como redigir ETP, TRP, ARP e orçamentos; lista de checagem. |
| `.claude/commands/` | Comandos do Claude | `/nova-demanda`, `/buscar-codigos`, `/especificar-item`, `/pesquisar-precos`, `/gerar-pacote`, `/advogado-do-diabo`, `/lancar-mercurio`. |
| `tests/` | Testes automáticos | Rodam com `pytest`; usam dados fictícios e uma página falsa do Mercúrio. |

## Começar

Instalação no computador do PME: [INSTALACAO.md](INSTALACAO.md). Depois:

```
scripts\comprasusp.bat buscar-codigo "pilha alcalina 9v"
scripts\comprasusp.bat pacote exemplos\demanda-exemplo.yaml
scripts\comprasusp.bat mercurio preencher exemplos\demanda-exemplo.yaml --simular
```

Com o Claude Code aberto na pasta, o caminho mais simples é `/nova-demanda pilhas-lab` e seguir a conversa. No fim, `/gerar-pacote` roda o `pacote`.

### O fluxo de uma demanda, do começo ao fim

1. `/nova-demanda <apelido>` (ou `reaproveitar <PDF antigo>`): o Claude monta `entrada/<apelido>.yaml` conversando.
2. Coloque os PDFs dos orçamentos numa pasta (ex.: `entrada/orcamentos/`) e aponte cada um no campo `arquivo` do orçamento no YAML.
3. `/gerar-pacote entrada/<apelido>.yaml`: o Claude redige TRP, ETP e ARP e roda `comprasusp pacote`. Sai tudo em `saida/<apelido>/`.
4. Revise `checagem.md` e os PDFs.
5. `comprasusp mercurio preencher entrada/<apelido>.yaml`: login com a Senha Única, o robô preenche e anexa, a pessoa confere, salva e encaminha.

### Preciso estar no computador que já rodou o robô?

Não. O robô é um script do repositório e roda em qualquer Windows com Python, Git e Edge (o Edge já vem no Windows). O que fica preso a cada computador é só o **login**: o navegador do robô guarda a sessão em `%USERPROFILE%\.comprasusp
avegador`, então na primeira vez em um computador novo a pessoa faz login de novo. O que precisa mesmo é **um perfil no Mercúrio com acesso às demandas do PME**: por isso a primeira rodada real é com o Fernão (ou outra pessoa do PME) logado.

## Regras de segurança

- Nenhuma senha (Senha Única, Mercúrio, Compras.gov) entra no repositório, em prompts ou em arquivos. O robô usa o login que a pessoa faz na tela.
- O robô nunca clica em encaminhar/enviar/autorizar (trava no código e teste automático).
- Nenhum dado de aluno entra na conta do Claude.
- PDFs, planilhas e documentos assinados ficam no Drive da USP. Demandas reais (`entrada/*.yaml`) e documentos gerados (`saida/`) ficam só no computador do PME (estão no `.gitignore`).
- Todo documento gerado é rascunho até ser revisado e assinado no USPAssina.

## Próximos passos

1. Rodar `mercurio preencher` uma vez no Mercúrio de verdade, com uma demanda de rascunho e alguém do PME logado, e ajustar o rótulo que não for achado (o robô avisa qual). Dá para fazer por videochamada: a pessoa compartilha a tela e roda o comando.
2. Testar a API do Compras.gov a partir da rede da USP (daqui não deu para acessar; o cliente está pronto e testado com respostas simuladas).
3. Rodar o benchmark: gerar pacotes para metade dos dossiês e comparar com os reais (`exemplos/README.md`).
4. Cada devolução de Compras vira uma regra nova em `instrucoes/regras-compras.md` e, se der, em `checagem.py`.
