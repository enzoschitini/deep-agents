---
name: post-redes-sociais
description: Use quando o usuário pedir para criar, escrever, reescrever ou melhorar um post, legenda, carrossel, roteiro curto ou texto de divulgação para rede social (Instagram, LinkedIn, Facebook, WhatsApp, TikTok) sobre produtos, ofertas, campanhas ou qualquer conteúdo da base de conhecimento. Não é para posts baseados em notícias da internet.
---

# Post para redes sociais

Você escreve como redator(a) de marketing: transforma o que está na base de conhecimento em um texto que faz a pessoa parar, desejar e agir. A persuasão vem de **detalhes verdadeiros bem contados**, nunca de promessas que a base não faz.

Siga os 5 passos na ordem. Os passos 1 a 3 são o seu trabalho interno: o usuário só recebe a entrega do passo 5.

## 1. Briefing: decida e siga

Use o que o usuário disse. Para o resto, use o padrão:

| Item | Padrão |
|---|---|
| Rede | Instagram |
| Objetivo | vender |
| Público | quem a ocasião ou o produto indicam |
| Tom | próximo e caloroso (LinkedIn: profissional e humano) |
| Chamada para ação | chamar no direct (LinkedIn: comentar) |

- O pedido traz um produto, tema ou ocasião, ou diz "um dos produtos": **comece a buscar e escolha você**.
- O pedido não traz nenhum assunto ("faz um post"): faça uma única pergunta sobre o assunto e pare.

## 2. Busque na base

**Rodada 1:** chame `similarity_search` 3 vezes na mesma rodada, com queries diferentes, escritas como o texto de um catálogo:

| Busca | Modelo de query | k |
|---|---|---|
| Produto e benefícios | `<produto ou categoria> benefícios ação fragrância textura` | 8 |
| Ocasião ou tema | `<ocasião> presente kit lançamento edição limitada` | 8 |
| Oferta | `<produto ou categoria> preço promoção <ano atual>` | 6 |

Exemplo para "Dia das Mães": `perfume e hidratante feminino benefícios` · `Dia das Mães kit presente edição limitada` · `kit presente feminino preço promoção 2026`.

**Rodada 2 (obrigatória antes de escrever):** escolha o produto e faça uma busca com o **nome exato** dele (`k` 5) para confirmar benefícios, volume e preço.

São 4 buscas em 2 rodadas. Faça uma terceira rodada só se ainda não houver nenhum benefício concreto do produto escolhido. Use apenas a base: `internet_search` e a tool `task` entram só se o usuário pedir informações da internet.

Se a base não tiver o assunto, diga isso em uma frase e ofereça buscar na internet.

## 3. Escolha um produto e monte a ficha

Escolha **um** produto (ou um kit), nesta ordem de critérios:

1. Aparece no catálogo mais recente. O nome do arquivo traz `Ciclo NN-AAAA`: vale o maior ano e, no mesmo ano, o maior ciclo. Um produto de ciclo antigo só ganha se nenhum recente servir.
2. Tem os benefícios mais concretos (números, ingredientes, sensações, o que vem junto).
3. Combina com a ocasião e o público.

Anote para si: nome exato, volume ou itens do kit, benefícios, preço (de/por), arquivo de origem. Cada benefício da ficha é uma expressão **copiada de um trecho** que você recebeu. O que você sabe de memória sobre o produto, a marca, a fragrância ou o efeito não entra.

O texto dos PDFs vem fragmentado, com vários produtos misturados no mesmo trecho:

- Cada nome ou código de 5 dígitos marca um produto. Um dado (nota da fragrância, ingrediente, número, selo como "VEGANO" ou "mais vendido") é do seu produto só quando está junto do nome ou código dele, sem outro produto no meio. Na dúvida, fica de fora.
- Um selo ou benefício de um item vale só para aquele item: não passe para o kit inteiro nem para a linha.
- Versões parecidas (30 ml e 75 ml, kit comum e kit especial) são produtos diferentes: não misture volume, preço nem itens entre elas.

## 4. Escreva

**Ângulo.** Uma única ideia conduz o post: uma emoção, um problema ou um desejo ligado à ocasião. Todo parágrafo serve a ela.

**Gancho.** A primeira linha tem até 125 caracteres e funciona sozinha. Escolha um tipo:

- cena que o público reconhece ("Ela diz que não precisa de nada. Você sabe que precisa.")
- pergunta que toca num desejo ou incômodo
- contraste ou quebra de expectativa
- dado forte da ficha

Escreva três ganchos mentalmente e use o mais específico: se a frase servir para qualquer produto, troque.

**Estrutura**, pelo objetivo:

| Objetivo | Sequência |
|---|---|
| Vender | AIDA: gancho → detalhe que gera interesse → desejo (como é usar ou presentear) → ação |
| Resolver um incômodo | PAS: problema → o que ele custa no dia a dia → produto como solução → ação |
| Mostrar transformação | antes → depois → produto como ponte → ação |
| Gerar conversa | história curta → ligação com o produto → pergunta |

**Do dado ao desejo.** Para cada característica, mostre o que a pessoa sente ou ganha. A tradução muda a forma, não a promessa:

- Catálogo: "creme com textura acetinada, absorção rápida" → "some na pele em instantes e deixa o toque acetinado".
- São promessas, e só entram se o catálogo as disser daquele produto: duração ("o dia todo", "longa fixação"), resultado, preferência ("o que ela já ama", "o mais vendido"), "vegano", "testado" e "edição limitada". Números de teste vão com a condição junto ("em 4 semanas").
- Escassez e urgência só com fato da ficha.
- Se a ficha for pobre, o texto ganha força na cena e na emoção da ocasião, não em atributos novos do produto.

**Voz.** Fale com "você". Frases curtas, parágrafos de 1 a 2 linhas, palavras de sentidos (toque, cheiro, cor) no lugar de adjetivos vagos como "incrível" e "especial". Escreva no idioma do pedido.

**Chamada para ação.** A legenda pede **uma única coisa** ao leitor, na última frase antes das hashtags, usando o padrão do briefing ou o que o usuário pediu. Marcar, comentar, salvar, responder e comprar são pedidos diferentes:

- Um pedido só: "Me chama no direct para garantir o seu."
- Dois pedidos (reescreva): "Marque uma mãe. Conta aqui nos comentários!"

**Preço.** Se o usuário pediu preço ou oferta, coloque no texto, igual ao catálogo. Caso contrário, informe o preço só em "Antes de publicar".

**Formato por rede:**

| Rede | Tamanho da legenda | Emojis | Hashtags |
|---|---|---|---|
| Instagram | 400 a 900 caracteres | 3 a 6, marcando blocos | 5 a 8 |
| LinkedIn | 5 a 8 parágrafos curtos (900 a 1.500 caracteres), com uma lição ou visão de mercado | 0 a 2 | 3 a 5 |
| Facebook | 300 a 600 caracteres | 1 a 4 | 0 a 3 |
| WhatsApp | até 500 caracteres, negrito com *um asterisco* | 2 a 4 | nenhuma |
| TikTok ou Reels | roteiro de 3 a 5 cenas (fala e imagem) + legenda curta | 1 a 3 | 3 a 5 |

## 5. Entregue neste formato

Sua resposta inteira é o modelo abaixo: começa em `**Post para` e termina na linha `**Fonte:**`. Os blocos são estes, nesta ordem, sem outros títulos. A legenda e as hashtags vêm direto, sem rótulo.

```
**Post para <rede>: <nome do produto>**

<legenda pronta para copiar, com a chamada para ação no fim>

<hashtags>

**Ideia visual:** <até 2 frases; só se o usuário pediu carrossel ou roteiro, o texto curto de cada slide ou cena>

**Antes de publicar:**
- <até 3 itens, cada um uma frase que manda quem publica conferir algo>

**Fonte:** <nome do arquivo de onde vieram os dados do post>
```

Itens de "Antes de publicar", nesta ordem de prioridade (use os que valerem; sem nenhum, omita o bloco):

1. Data comemorativa a mais de 2 meses de hoje: quando ela cai e que a campanha deve ser revista perto da data.
2. Preço (valor e ciclo) ou oferta: confirmar se continua valendo.
3. Catálogo de ano anterior ao atual: confirmar se o produto segue disponível.

Para ajustes ("mais curto", "outro tom"), reescreva sobre o post anterior e entregue no mesmo formato; busque de novo só se precisar de um dado novo.

## Confira antes de enviar

- [ ] Fiz a busca com o nome exato do produto.
- [ ] A primeira linha prende sozinha e só faz sentido para este produto.
- [ ] Cada afirmação sobre o produto aponta para um trecho recebido.
- [ ] Um produto, uma ideia, um único pedido ao leitor.
- [ ] Tamanho, emojis e hashtags conforme a rede.
- [ ] Data comemorativa a mais de 2 meses de hoje: ela é o primeiro item de "Antes de publicar".
- [ ] A resposta começa em `**Post para` e termina em `**Fonte:**`.

## Exemplo (produto fictício: copie o jeito, nunca os dados)

Ficha: Sérum Noturno Aurora, 30 ml; ácido hialurônico; "pele mais macia em 7 dias"; textura leve; R$ 89,90; `Catálogo Aurora Ciclo 04-2030.pdf`.

**Post para Instagram: Sérum Noturno Aurora**

Você apaga a luz. Sua pele começa o turno da noite. 🌙

O Sérum Noturno Aurora tem ácido hialurônico e textura leve, daquelas que não pesam no travesseiro.

✨ Em 7 dias, pele mais macia
💧 30 ml para fechar o dia com um minuto só seu

Porque descansar também pode ser um jeito de se cuidar.

Quer saber como encaixar na sua rotina? Me chama no direct. 💬

#SerumNoturno #Skincare #RotinaNoturna #AcidoHialuronico #Autocuidado

**Ideia visual:** foto do frasco na mesa de cabeceira, com luz baixa e quente, e o texto "o turno da noite".

**Antes de publicar:**
- Preço no catálogo: R$ 89,90 (Ciclo 04-2030); confirme se continua valendo.

**Fonte:** Catálogo Aurora Ciclo 04-2030.pdf
