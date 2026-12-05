# 01 · Fundamentos

Tudo aqui sai de `src/frontend/web/chat/styles/tokens.css` e `base.css`. O tracing repete os mesmos tokens (ver [04-tracing.md](04-tracing.md)).

## 1. Cor

### 1.1 Como o tema funciona

- `:root { color-scheme: light dark; }` e cada token de cor usa `light-dark(claro, escuro)`. Sem atributo = **automático** (segue o sistema).
- `<html data-theme="light|dark">` força um tema. `data-font` e `data-size` mudam a fonte e o tamanho das respostas.
- `js/theme_boot.js` (script síncrono no `<head>`) aplica as preferências salvas **antes do primeiro desenho**, evitando o "lampejo" de tema errado. Chaves no `localStorage`: `deep-agents:theme`, `deep-agents:font`, `deep-agents:size`.
- Quando o valor escolhido é o padrão (`auto`, `serif`, `normal`), o atributo `data-*` é removido (ver `js/core/theme.js`).
- **Regra**: nunca escreva cor literal em CSS de tela. Use token. Exceções legítimas estão na seção 1.6.

### 1.2 Superfícies

| Token | Claro | Escuro | Uso |
|---|---|---|---|
| `--bg` | `#ffffff` | `#191919` | Fundo da página, área principal, painéis direitos, campos de busca em diálogo. |
| `--side` | `#f9f9f9` | `#1f1f1f` | Sidebar, fundo de "tela de trabalho" (quadro), cartões embutidos (`app-card-box`, `kb-file-list`, corpo de rascunho), carrossel. |
| `--raised` | `#ffffff` | `#303030` | Superfície elevada sobre `--bg`/`--side`: compositor, cartões de conteúdo, nós, inputs, opções selecionáveis. |
| `--overlay` | `#ffffff` | `#2a2a2a` | Flutuantes: menu, diálogo, toast, tooltip, popover, cabeçalho fixo de tabela, setas do carrossel. |
| `--code` | `#f7f7f7` | `#141414` | Blocos de código, `pre` do prompt de sistema, fonte de arquivos. |

Ordem mental de "altura" no escuro: `--code` (mais fundo) < `--bg` < `--side` < `--overlay` < `--raised`. No claro tudo é branco/quase branco e a separação vem de `--line` e sombra.

### 1.3 Texto

| Token | Claro | Escuro | Papel |
|---|---|---|---|
| `--text` | `#131313` | `#ffffffed` | Texto principal, títulos. |
| `--text-2` | `#383838` | `#c2c2c2` | Texto secundário: descrições, corpo de cartão, rótulos de controle. |
| `--muted` | `#0000008c` (≈55%) | `#ffffff91` (≈57%) | Metadados, subtítulos, ícones inativos, hints. |
| `--faint` | `#00000066` (40%) | `#ffffff66` (40%) | Placeholders, disclaimers, timestamps, atalhos, estados desabilitados. **Só para o que não é essencial** (ver 1.7). |

### 1.4 Interação e divisores (sempre translúcidos)

| Token | Claro | Escuro | Uso |
|---|---|---|---|
| `--hover` | `#0000000d` (5%) | `#ffffff13` (7%) | Fundo de hover; também fundo "neutro" de chips, pílulas, trilhos de segmented e inputs preenchidos. |
| `--active` | `#00000014` (8%) | `#ffffff21` (13%) | Item atual/selecionado em listas e navegação; hover de inputs preenchidos; tags. |
| `--line` | `#0000001a` (10%) | `#ffffff14` (8%) | Bordas e divisores padrão. |
| `--line-strong` | `#00000029` (16%) | `#ffffff29` (16%) | Bordas de campo, botões, cartões elevados, trilho de switch, pontilhado "vazio". |
| `--user` | `#0000000d` | `#ffffff0d` | Balão da mensagem do usuário. |
| `--shadow` | `#00000013` | `#00000033` | Cor de **todas** as sombras (use dentro de `box-shadow`, nunca preto literal). |

### 1.5 Marca, semântica e dados

| Token | Claro | Escuro | Uso |
|---|---|---|---|
| `--accent` | `#d97757` | igual | Laranja da marca. Seleção (borda/anel), foco de compositor, progresso, avatar, ponto "agora", sparkle, hover do botão "+". Não é para texto pequeno sobre branco. |
| `--brand` | `#c6613f` | igual | Laranja mais escuro para **preenchimento com texto branco**: botão enviar, badge "New", números de passo, nomes de bolhas. Contraste melhor com `#fff`. |
| `--link` | `#1757ac` | `#6aabf1` | Links, anel de foco (`:focus-visible`), borda de input focado, check de item de menu. |
| `--chart` | `#2a78d6` | `#3987e5` | Séries/barras de gráfico, switch ligado, medidores, números em JSON. |
| `--ok` | `#17795a` | `#5fd3a4` | Sucesso, "done", strings em JSON. |
| `--err` | `#b42318` | `#ff8a80` | Erro, ação destrutiva (texto/ícone). |
| `--err-bg` | `#b4231814` | `#ff8a801a` | Fundo translúcido de erro (aviso, hover de item perigoso). |

Convenção de **estado semântico** (receita):
- Texto/ícone: `var(--ok|--err)`.
- Fundo suave de sucesso: `color-mix(in srgb, var(--ok) 16%, transparent)`; de erro: `var(--err-bg)`.
- Borda de erro: `var(--err)`.

Paleta de **categorias** (avatares/ícones de aplicações, cores de canal, aurora de geração). Não é token; vive em `js/views/app_icon.js` (`PALETTE`) e é reutilizada literalmente:

| Hex | Nome informal |
|---|---|
| `#d97757` | Laranja (marca) |
| `#7c8f6a` | Verde-sálvia |
| `#6a9bcc` | Azul-acinzentado |
| `#a3689b` | Ameixa |
| `#c9a14a` | Ocre |

Atribuição de cor a uma aplicação: índice fixo em `COLORS` (`parser: 0`, `images: 3`, `content: 2`) ou, se não houver, `hash(id) % 5`. Combinações de "gradiente de IA": `#d97757 → #a3689b → #6a9bcc` (barra de progresso) e conic `#d97757, #a3689b, #6a9bcc, #7c8f6a` (orbe, aurora).

### 1.6 Cores literais permitidas (exceções documentadas)

| Valor | Onde | Por quê |
|---|---|---|
| `#fff` | Texto/ícone sobre `--brand`/`--accent`/cores de categoria/preenchimentos escuros; knob do switch. | Contraste sobre fundo saturado. |
| `#14100e` | Olhos da marca (`.mark`, logo). | Parte do logotipo. |
| `#0008`, `#0007`, `#0009`, `#05050ad9` | Scrim da sidebar móvel, `::backdrop` de diálogo, barra de ferramentas sobre imagem, fundo do lightbox. | Camadas escuras que independem do tema. |
| `#0006` | Sombra do diálogo. | Sombra mais pesada que `--shadow`. |
| `#c4372f` | `.btn-danger` (preenchido). | Vermelho sólido com texto branco, igual nos dois temas. |
| `#ffffff14…#ffffff3a`, `#ffffffa6` | Controles sobre imagem/lightbox. | Sempre sobre fundo escuro. |
| `#fff` em `.file-frame`, `#111` em `.il-img` | Iframe de arquivo e imagem ampliada. | Conteúdo externo precisa de fundo neutro. |

### 1.7 Contraste e uso de `--faint`

`--faint` (alfa 40%) rende ≈ 2,8:1 sobre branco e ≈ 4:1 sobre `#191919`: **abaixo de AA para texto pequeno**. Use-o apenas em informação redundante (atalho de teclado, contador, placeholder, rodapé). Informação que o usuário precisa ler vai em `--muted` (≈ 4,7:1 no claro) ou mais forte. `--muted` sobre `--hover` no escuro fica próximo do limite: não reduza mais.

## 2. Tipografia

### 2.1 Famílias

| Token | Pilha | Uso |
|---|---|---|
| `--sans` | `"Inter Variable", system-ui, "Segoe UI", sans-serif` | Interface: controles, rótulos, tabelas, metadados, títulos de seção. |
| `--serif` | `"Source Serif 4", Georgia, "Times New Roman", serif` | Voz do produto: títulos de página (H1), saudação, respostas do assistente (padrão), título de rascunho, prompt no lightbox, corpo de "folds" de raciocínio, avatar-letra. |
| `--mono` | `ui-monospace, "Cascadia Code", Consolas, Menlo, monospace` | Código, métricas por mensagem, tempos, JSON, nomes técnicos (`code`), extensão de arquivo. |
| `--answer-font` | `var(--serif)` (muda com `data-font`) | Fonte do texto de resposta. `sans` e `system` são alternativas do usuário. |

Fontes **locais** (sem CDN): `fonts/inter-latin.woff2` (peso 100–900, variável) e `fonts/source-serif-4-latin(.italic).woff2` (200–900). `font-display: swap`; as duas regulares têm `<link rel="preload">` no `index.html`. Source Serif 4 tem licença própria em `fonts/source-serif-4.LICENSE`.

Base do `body`: `font: 400 14px/1.5 var(--sans)` com `-webkit-font-smoothing: antialiased`.

### 2.2 Escala em uso

Valores reais encontrados (frequência alta → baixa). Trate como a escala oficial; não invente tamanhos intermediários.

| Tamanho | Uso típico |
|---|---|
| 11 / 11.5px | Contadores, tempos mono, rótulos de eixo, micro-etiquetas. |
| 12 / 12.5px | Metadados, hints, subtítulos de topo, legendas, estimativas, badges, headings de sidebar. |
| 13 / 13.5px | Texto secundário de painel, rótulos de segmented, chips, hint de linha de configuração, saída de tabela. |
| **14px** | **Corpo padrão da UI** (botões, itens de menu/lista, diálogos). |
| 14.5 / 15 / 15.5px | Corpo de cartão de conteúdo; texto de mensagem (15); resposta do assistente (15.5, ajustável); entrada do compositor (15 / 15.5). |
| 16px | Nome de item de lista, descrição de página de detalhe, título de bloco menor. |
| 17 / 18px | Título de seção (17), título de bloco (18), título de diálogo (17). |
| 20 / 22px | Marca na sidebar (20, serif), títulos de run. |
| 24–28px | H1 de detalhe (28 sans 500), H1 de configurações (28 serif), valor de KPI (26–28, 600), H1 móvel (24–26). |
| **32px** | **H1 de catálogo/home** (serif 400, 32/38.4 na saudação, `line-height: 1.2` nas páginas). |

Tamanho das respostas por preferência (`data-size`): pequeno `answer 14px / message 13.5px`; normal `15.5px / 15px`; grande `18px / 17px`.

### 2.3 Pesos

Inter é variável, então o projeto usa pesos intermediários de propósito:

| Peso | Uso |
|---|---|
| 400 | Texto corrido; H1 serif (também 360 na saudação, para ficar mais leve). |
| 440 | Itens de navegação e rótulos de sidebar. |
| 500 | Rótulos de campo, botões (`.btn`), itens destacados, nomes de linha. |
| 520 | Cabeçalhos pequenos (`side-heading`), aba atual, título de arquivo/topo. |
| 560 | Nomes de entidades (agente, app, rótulo `cp-label`), títulos de painel. |
| 600 | Títulos (h2/h3), cabeçalhos de tabela, valores de KPI. |
| 650 | Badges de agente, iniciais. |

### 2.4 Papéis tipográficos (receitas)

```css
/* H1 de página de catálogo/home */      font: 400 32px/1.2 var(--serif);
/* H1 de configurações / tracing */       font: 400 28px/1.2 var(--serif);
/* H1 de detalhe (hero de aplicação) */   font: 500 28px/1.2 var(--sans);
/* Título de seção */                     font-size: 17px; font-weight: 600;
/* Título de bloco (detalhe) */           font-size: 18px; font-weight: 600;
/* Título de grupo de configuração */     font-size: 16px; font-weight: 600;
/* Nome de item de lista */               font-size: 16px; font-weight: 500;
/* Corpo */                               font: 400 14px/1.5 var(--sans);
/* Descrição longa (detalhe) */           font-size: 16px; line-height: 1.6; max-width: 68ch;
/* Resposta do assistente */              font: 400 var(--answer-size)/1.5 var(--answer-font);
/* Metadado */                            font-size: 12px–12.5px; color: var(--muted);
/* Eyebrow / seção de painel */           font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: .04em; color: var(--muted);
/* Mono pequeno (tempo, métrica) */       font: 11px var(--mono); color: var(--faint);
/* Números alinhados */                   font-variant-numeric: tabular-nums;
```

Regras:
- **Medida de leitura**: parágrafos longos limitados a `max-width: 68ch` (detalhe) ou `60ch` (legenda do carrossel).
- **Números** em tabelas, contadores, tempos, preços e percentuais sempre com `font-variant-numeric: tabular-nums`.
- Truncar com `white-space: nowrap; overflow: hidden; text-overflow: ellipsis` e `min-width: 0` no pai flex. Para duas linhas, `-webkit-line-clamp: 2`.
- Quebra de texto de usuário/IA: `overflow-wrap: anywhere`.
- Markdown de resposta (`.answer`): ver `02-components.md`, seção "Conteúdo de resposta".

## 3. Espaçamento

Não há tokens de espaçamento; o código usa uma escala **implícita** em px. Use só estes valores:

`2 · 4 · 6 · 8 · 10 · 12 · 14 · 16 · 18 · 20 · 24 · 28 · 32 · 36 · 40 · 48 · 56 · 72`

| Contexto | Valor |
|---|---|
| Entre ícone e rótulo em botão/item | 6–10px (`gap: 8px` é o padrão) |
| Padding horizontal de botão | 14px (`.btn`), 10–12px (compacto), 16–20px (CTA) |
| Padding de cartão | 12–16px (corpo), 14–20px (cartões de página) |
| Gap em grades de cartões | 12px (padrão), 14px (rascunhos), 10px (imagens) |
| Entre seções de página | 36–40px (`margin-bottom`) |
| Entre campos de formulário/painel | 18–22px (campos), 6–8px (rótulo → controle) |
| Padding de página | `28px 32px 72px` (desktop) → `12px 16px 48px` (≤ 820px) |
| Padding de painel lateral | 16px (corpo), `10px 12px 0` (barra de abas) |
| Padding de linha de lista | `14px 12px` com `margin: 0 -12px` (o hover "vaza" para as bordas) |

Truque recorrente: **linha de lista com margem negativa** (`padding: 14px 12px; margin: 0 -12px; border-radius: 12px`) para o hover ter cantos arredondados sem desalinhar o texto.

## 4. Forma: raios, bordas, sombras

### 4.1 Raios

| Raio | Onde |
|---|---|
| `4px` | Barras de gráfico, `code` inline, pequenos blocos. |
| `6–7px` | Botões de ação (`.action`), botões internos do segmented, tags mono. |
| **`8px`** | **Controles**: `.btn`, `.icon-btn`, inputs, selects, itens de menu/nav, chips retangulares. |
| `9–10px` | Trilho de segmented (9), campos grandes e busca (10), opções de painel, badges de app pequenos (9). |
| **`12px`** | Menu, bolha do usuário, bloco de código, linha de lista, cartão de arquivo, estado vazio, avisos. |
| `14px` | Compositor da home, cartões de conteúdo/rascunho, nós do quadro, caixas de página. |
| `16px` | Diálogo, carrossel, cartão de rascunho, badge grande de aplicação (64px). |
| `18px 18px 6px 18px` | Balão de usuário nos apps (cauda no canto inferior direito). |
| `22px` | Compositor dos apps. |
| `99px` | Pílulas/chips/etiquetas, trilho do switch, barras de progresso. |
| `50%` | Avatares, botão enviar dos apps, setas do carrossel, bolinhas. |
| `30%` | `.mark` (a carinha da marca). |
| `var(--radius)` = 12px / `var(--radius-sm)` = 8px | Só no tracing (apelidos). |

Regra de ouro: **raio externo = raio interno + padding**. Um cartão de 14px com padding de 6px contém itens de ~8px.

### 4.2 Bordas

- Padrão: `1px solid var(--line)`. Elevado/campo/botão: `1px solid var(--line-strong)`.
- **Vazio / dropzone**: `1px dashed var(--line-strong)`, raio 12–14px, texto `--muted` centralizado.
- Divisores internos entre linhas: `border-top: 1px solid var(--line)` na linha seguinte (`.app-fact + .app-fact`).
- Cartão "inset" estilo compositor: `box-shadow: inset 0 0 0 1px var(--line)` em vez de `border` (`.composer`).
- Seleção: borda `--accent` + anel `0 0 0 1px var(--accent)` + fundo `color-mix(in srgb, var(--accent) 10%, var(--raised))`.
- Abas: sublinhado de 2px (`border-bottom: 2px solid var(--text)`) com `margin-bottom: -1px` para encostar na linha da barra.

### 4.3 Elevação (sombras)

Todas usam `var(--shadow)`. Quatro degraus:

| Degrau | CSS | Uso |
|---|---|---|
| 0 · plano | só borda | Listas, tabelas, cartões embutidos em `--side`. |
| 1 · repouso | `0 1px 3px var(--shadow)` / `0 2px 10px var(--shadow)` | Nós do quadro, cartões de conteúdo/imagem, segmented ativo (`0 1px 3px` + `inset 0 0 0 1px var(--line)`). |
| 2 · destaque | `0 4px 20px var(--shadow)` (compositor home), `0 3px 10px` (nó em hover), `0 8px 22px` (card de sugestão em hover), `0 4px 14px` (setas) | Compositor, hover de cartões clicáveis (junto com `translate: 0 -3px`). |
| 3 · flutuante | `0 8px 28px var(--shadow)` (menu, toast, popover), `0 10px 28px` (nó arrastado), `0 24px 60px #0006` (diálogo), `-8px 0 24px var(--shadow)` (painel off-canvas) | Tudo que flutua sobre a página. |

Anel de foco "suave" do compositor dos apps: `0 0 0 4px color-mix(in srgb, var(--accent) 16%, transparent)` somado à sombra de repouso, com borda `color-mix(in srgb, var(--accent) 70%, var(--line-strong))`.

## 5. Movimento

### 5.1 Durações e curvas

| Duração | Para quê |
|---|---|
| `.12s` | Hover de fundo/borda, aparecer de ações, escala do botão enviar. |
| `.15s` | Opacidade de setas/ações, rotação de chevron, sublinhar dots, sombras de cartões. |
| `.18s` | Largura da sidebar (recolher), entrada de toast, `appear` do menu `.12s`, diálogo `.14s`. |
| `.2–.22s` | Painéis off-canvas (`translate`), sidebar móvel (`transform`). |
| `.35s ease` | Troca de slide do carrossel. |
| `.5s cubic-bezier(.2,.7,.2,1)` | Entrada de cartões novos (`cf-in`), revelação de imagem (1.2s, mesma curva). |
| `.8s linear` | Spinner (`spin`). |
| `1–2.8s` | Loops de "trabalhando" (pulso, shimmer, twinkle). |

Curva padrão: `ease` (omitida). Para "entrar com personalidade": `cubic-bezier(.2, .7, .2, 1)`.

### 5.2 Animações nomeadas (reutilize antes de criar)

| Nome | Efeito | Onde |
|---|---|---|
| `appear` | Surge 3px abaixo com `scale(.98)` e opacidade. | Menu, diálogo, toast. |
| `spin` | Rotação contínua. | Spinner, ícone de "carregando". |
| `pulse` / `blink` | Marca pulsa e pisca olhos. | `.mark.working`. |
| `shimmer` | Brilho correndo em texto (via `background-clip: text`). | Título do timeline em execução. |
| `cf-shimmer` / `db-shimmer` | Esqueleto de linha/cartão. | Placeholders. |
| `brand-twinkle` | Estrela pulsa e gira. | Avatar da IA ocupado. |
| `cf-in` | Entrada de baixo para cima, escalonada com `--i`. | Cartões de rascunho. |
| `ic-reveal`/`ic-sweep`/`ic-fly` | Desfoque → nítido, varredura de luz, partículas. | Imagem recém-gerada. |

### 5.3 Reduced motion (obrigatório)

Todo CSS novo com animação precisa de um destes:

```css
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation-duration: .001ms !important; animation-iteration-count: 1 !important; transition: none !important; }
}
```
O `base.css` já aplica isso globalmente; telas de aplicação repetem com escopo (`.cw *`, `.iw *`) usando `.01ms`. Transformações decorativas em hover também são removidas (ex.: `.brand-mark`).

Para dispositivos sem hover: `@media (hover: none)` deixa ações escondidas sempre visíveis (`.actions`, `.ic-tools`, setas do carrossel).

## 6. Camadas (z-index)

| z | Quem |
|---|---|
| 1–5 | Dentro de componente: tooltip de gráfico, "ir para o fim" (5), arrastando (5), pseudo-elementos. |
| 10 | Controles flutuantes do quadro (paleta, zoom). |
| 12 | Gaveta de resultado do Parser. |
| 20 | Popover do quadro. |
| 25 | Scrim da sidebar móvel. |
| 30 | Sidebar móvel; painéis laterais off-canvas. |
| 40 | Painel de arquivo em tela cheia (< 1100px). |
| 50 | Menu suspenso. |
| 60 | Toast; lightbox de imagem. |
| 100 | "Fantasma" de arrastar item da paleta. |
| 1000 / 1100 | Tooltip e toasts do tracing. |

Diálogos usam `<dialog>` + `showModal()` (top layer do navegador), sem z-index.

## 7. Breakpoints

Mobile-first **não** é usado: o CSS é desktop-first com `max-width`. Pontos de quebra reais:

| Largura | O que muda |
|---|---|
| `≤ 1099px` | Painel de arquivo vira tela cheia (`position: fixed; inset: 0`). |
| `≤ 900px` | Painel de configurações dos apps (340px) vira off-canvas à direita, com botão de abrir na barra de topo; paleta do quadro vira linha; gaveta do Parser ocupa a largura. |
| `≥ 821px` | Sidebar pode ser recolhida a "rail" de 52px (`.app.collapsed`). |
| `≤ 820px` | Sidebar vira gaveta (86vw, max 288px) com scrim; páginas passam a `padding: 12px 16px 48px`; grids de detalhe viram 1 coluna; títulos H1 de 32→26/24px; abas de configuração viram linha rolável. |
| `≤ 760px` | (tracing) grids de 2–4 colunas viram 1. |
| `≤ 640px` | Diálogo de agente empilha; lista de agentes vira carrossel horizontal; compositor dos apps compacta (esconde estimativa, rótulos). |
| `≤ 560px` | Linhas de configuração empilham; tiles em 1 coluna; cabeçalho de arquivo quebra. |
| `(hover: none)` | Ações de hover ficam sempre visíveis. |

## 8. Layout e larguras

| Medida | Valor | Token |
|---|---|---|
| Sidebar | 288px (recolhida: 52px) | `--side-width`, `--rail-width` |
| Coluna do chat | 752px (home: 672px) | `--column`, `--home-column` |
| Página de catálogo/detalhe/Knowledge | `max-width: 1040px`, padding `28px 32px 72px` | — |
| Configurações | `max-width: 900px`; grade `180px | 1fr`, gap 40px | — |
| Detalhe de aplicação | grade `1fr | 240px`, gap 48px | — |
| Barra de topo do chat | altura 44px | — |
| Barra de topo de app/tracing | altura 56px, borda inferior `--line` | `--topbar-h` (tracing) |
| Painel direito de app | 340px, borda esquerda | — |
| Painel de arquivo | `clamp(360px, 46vw, 820px)` | — |
| Compositor (home) | até 672px; (apps) 820px (images), 920px (content) | — |
| Grade de cartões | `repeat(auto-fit/auto-fill, minmax(210–380px, 1fr))` | — |

Estrutura do shell:

```
.app (flex, 100dvh)
 ├─ .sidebar            (288px | 52px | off-canvas)
 ├─ .scrim              (só móvel)
 ├─ .main[data-view][data-panel]   (flex:1, coluna)
 │    ├─ .topbar (44px) + .scroll > .column + .dock   ← chat
 │    └─ .settings | .apps | .kb  (páginas; escondem topbar/scroll/dock via data-panel)
 └─ .file-panel          (direita, opcional)
```

`data-view="home"` centraliza o compositor e esconde o histórico; `data-panel="applications|settings|knowledge"` troca a área principal.

## 9. Ícones

- **Sprite SVG inline** no início do `index.html` (`<symbol id="i-nome" viewBox="0 0 24 24">`), usado por `<svg class="icon"><use href="#i-nome"/></svg>` ou pelo helper `icon("nome")`.
- Estilo: **traço** (`fill: none; stroke: currentColor`), `stroke-width: 1.6`, pontas e juntas arredondadas. Tamanho 18px (`.icon`), 14px (`.icon-sm`), 15–16px dentro de botões de ação/itens de menu, 24px/32px em badges de página. Preenchidos só `i-stop`, `i-play`, `i-dots` (pontos).
- Herdam a cor (`currentColor`): ícone inativo é `--muted`; ativo/hover, `--text`.
- Ícones de seta são **um só** (`i-chevron`, aponta para baixo) girado por CSS: voltar `rotate: 90deg`, próximo `-90deg`, recolhido `-90deg` (gira de volta ao abrir). Não crie `i-arrow-left`.
- Para estados: `check` ↔ `copy`/`x` em botões de copiar (1,5s).

Inventário atual (39): `panel plus search send stop copy check x chevron dots pencil trash pin retry down bot globe wrench list sparkle gear user palette chart database file download image wand sliders shuffle apps clock minus fit tidy play info braces`.

**Adicionar um ícone**: novo `<symbol id="i-…" viewBox="0 0 24 24">` com 1 ou 2 traços, geometria em grade de 24, sem `fill`, sem cor. Reutilize antes de criar.

### 9.1 Marca e glifos de aplicação

- **Marca**: quadrado arredondado laranja (`#d97757`, raio 9/32) com dois olhos ovais `#14100e` (`ellipse cx 11/21, cy 18.5, rx 2.6, ry 3.2`) e uma coroa de louros (allori) verde sobre a borda do topo; as variantes estudadas estão em `logo-variants.html`. Versões: SVG (`icon.svg`, `logoMark()`), CSS (`.mark`, 22px / `.mark-lg` 32px, raio 30%) e avatar com estrela (`brandAvatar()`, 30px, estrela `--accent` no canto superior direito que pulsa quando ocupado).
- **Glifo de aplicação** (`appIcon(id, name)`): SVG 48×48, `rx 12`, fundo de cor da paleta de categorias e **desenho de traço branco** (`stroke-width` 2.2–2.6, pontas redondas) do que a aplicação faz, com um "brilho" (+) no canto superior direito para as de IA. Sem glifo definido: inicial do nome em serifa 24px sobre a cor por hash.
- Tamanhos do badge de app: 46px (lista, raio 12), 64px (hero, raio 16), 32px (barra de topo, raio 9).
