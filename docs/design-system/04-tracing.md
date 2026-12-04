# 04 · Tracing (painel de rastreamento)

`src/frontend/tracing/` é um app separado (um único HTML estático montado por `build.py` a partir de `src/css/*.css` e `src/js/*.js`), com **o mesmo design system do app principal** e algumas extensões para dados densos. Esta página só documenta o que é **diferente ou adicional**; tudo o mais (superfícies, texto, tipografia, raios, foco, movimento) é idêntico ao [01-foundations.md](01-foundations.md).

## 1. Relação com o app

- `00_tokens.css` repete literalmente os tokens de cor/fonte/largura de `web/chat/styles/tokens.css`. **Se um token do app mudar, o tracing precisa acompanhar** (hoje é cópia manual; ver "Dívidas conhecidas" em `05-building-new.md`).
- Tema: automático por padrão; `data-theme="light|dark"` força.
- Mesmo layout de shell: sidebar 288px/52px (recolhível), topbar de 56px com migalhas, página centrada (`.page`, `max-width: 1180px`, padding `28px 32px 72px`).
- Mesmos botões (`.btn`, `.btn.primary`, `.btn.ghost`, `.btn.icon`, `.btn.sm`), campos (`.input`, `.select`, `.input.search`), segmented (`.seg`), abas sublinhadas (`.tabs/.tab`), tiles (`.kpi`), tabelas (`table.t`) e estados (`.empty`, `.loading`, `.errbox`).
- **Aliases de compatibilidade** (nomes antigos → tokens atuais): `--panel=--bg`, `--panel-2=--side`, `--panel-3=--active`, `--border=--line`, `--border-strong=--line-strong`, `--accent-strong=--text`, `--accent-soft=--active`, `--accent-text=--bg`, `--sel=--active`, `--shadow-lg=0 8px 28px var(--shadow)`, `--font-ui=--sans`, `--font-mono=--mono`, `--radius=12px`, `--radius-sm=8px`, `--sidebar-w`, `--topbar-h=56px`. **Em CSS novo use os tokens atuais, não os aliases.**

## 2. Tokens extras

### 2.1 Semânticos adicionais (a web só tem `ok`/`err`)

| Token | Claro | Escuro | Fundo suave |
|---|---|---|---|
| `--warn` | `#9a5b00` | `#f0b95a` | `--warn-soft` = `color-mix(in srgb, var(--warn) 16%, transparent)` |
| `--info` | `#1757ac` | `#6aabf1` | `--info-soft` (14%) |
| `--purple` | `#6d3fc0` | `#b79cff` | `--purple-soft` (15%) |
| `--pink` | `#b02a6a` | `#f48fb8` | `--pink-soft` (15%) |
| `--ok` / `--err` | (iguais à web) | | `--ok-soft` (15%) / `--err-soft` = `--err-bg` |

Padrão de **badge/aviso semântico**: texto na cor cheia + fundo `-soft` (nunca borda cheia, exceto erro grave: `1px solid var(--err)` + `--err-soft`).

### 2.2 Tipos de span (cor por **natureza** do passo no trace)

| Token | Claro | Escuro | Tipo |
|---|---|---|---|
| `--k-llm` | `#6d3fc0` | `#b79cff` | Chamada ao modelo (`llm`) |
| `--k-tool` | `#1f7fb8` | `#5fb8e8` | Ferramenta (`tool`) |
| `--k-chain` | `#7b7b7b` | `#9a9a9a` | Cadeia / sumarização (`chain`, `summarization`) |
| `--k-subagent` | `#c9731f` | `#f0a550` | Subagente / tarefa assíncrona (`subagent`, `async_task`) |
| `--k-skill` | `#b02a6a` | `#f48fb8` | Skill |
| `--k-file` | `#17795a` | `#5fd3a4` | Arquivo |
| `--k-todos` | `#4a55c4` | `#a5b4fc` | Lista de tarefas |
| `--k-code` | `#555555` | `#c8c8c8` | Execução de código (`code_eval`) |

Uso: `.kind-<tipo> { --kc: var(--k-…) }`; o ponto de tipo `.kind-dot` (9px, raio 3px) e barras do trace herdam `--kc`. A cor **identifica a categoria**, não o estado; o estado (erro) usa `--err` por cima (`tv-bar-err`, listras diagonais para span em aberto com erro).

### 2.3 Séries de gráfico (categóricas, legíveis nos dois temas)

| Token | Claro | Escuro |
|---|---|---|
| `--c1` | `--chart` `#2a78d6` | `#3987e5` |
| `--c2` | `#d97757` | `#e8916f` |
| `--c3` | `#17795a` | `#5fd3a4` |
| `--c4` | `#6d3fc0` | `#b79cff` |
| `--c5` | `#c9931f` | `#f0c35a` |
| `--c6` | `#b02a6a` | `#f48fb8` |
| `--c7` | `#1f9aa8` | `#5fd0dc` |
| `--c8` | `#7b7b7b` | `#a8a8a8` |

Regras de uso (boas práticas de dataviz já seguidas):
- Ordem fixa `c1 → c8`; mais de 8 séries → agrupe em "Outros" (`c8`).
- Cor nunca é o único canal: sempre rótulo/legenda/valor e hover com tooltip.
- Estado ruim em gráfico (erro) usa `--err`, não uma série.

## 3. Componentes próprios

| Componente | Classes | Receita |
|---|---|---|
| **Badge** | `.badge` (+ `.ok .err .warn .info .purple .pink .accent`, `.dot`) | Pílula 22px, `0 10px`, 12.5/500, fundo `--active` e texto `--text-2`; variantes usam `-soft` + cor cheia; `.accent` = `color-mix(accent 18%)` + `--brand`. Ponto 6px `currentColor`. |
| **Chip** | `.chip`, `.chip.mono` | 24px, raio 8px, fundo `--hover`, 12.5px (mono 12px). |
| **KPI** | `.kpi` (`.label .value .sub`), `.db-delta` | Valor 26px/600 tabular; delta 11.5/600 com `.good`(`--ok`) `.bad`(`--err`) `.neutral`(`--muted`). |
| **Cartão** | `.card` (`.card-head`, `.card-body`) | `--bg`, borda `--line`, raio 14px; título 15/600. |
| **Tabela** | `.table-wrap` + `table.t` | Ver 02 §5.9; linha com erro: `box-shadow: inset 3px 0 0 var(--err)` na 1ª célula. |
| **Painéis divididos** | `.split`, `.pane`, `.splitter` | Divisor arrastável de 5px (linha 1px `--line`; hover/arrasto `--link` 2px). |
| **JSON tree** | `.jt` (`.k .s .n .b .z .dim .tog .more`) | Mono 12.5/1.6, chave 500, string `--ok`, número `--chart`, booleano `--brand`, nulo `--faint`; nós recolhíveis. |
| **Código** | `.code` + `.copy` | `--code`, borda `--line`, raio 10px; botão copiar aparece no hover. |
| **Tooltip** | `.tip` | `--overlay`, 12.5px, `z-index: 1000`, `pointer-events:none`. |
| **Lista de chave-valor** | `.kv` | Grade `max-content | 1fr`, gap `6px 16px`, `dt` `--muted`. |
| **Contador de página** | `.rv-count`, `.sv-count` | Pílula 22px `--panel-3`, 12/600 tabular, some quando vazia. |
| **Filtro em chip** | `.rv-chip` (`.on`, `.n`, `.dot`) | 28px, raio 14px, borda `--border-strong`; ativo `--active`. |
| **Métrica do run** | `.tv-m` | Bloco 96px+ com rótulo 12px, valor 18/600, sub 11px; variante erro `--err-bg`. |
| **Faixa de aviso** | `.tv-warn` | Linha cheia `--warn-soft` + `--warn`, 12.5/500. |

Prefixos por view: `db-` dashboard, `rv-` runs, `sv-` sessions, `tv-` trace, `sd-` detalhe de span, `ms-` mensagens/markdown, `rt-` abas do run, `pm-` prompts, `dx-` dados, `ch-` gráficos.

## 4. Gráficos SVG (`TA.charts`, prefixo `.ch-`)

- Contêiner `.ch` com `.ch-svg` (`width:100%; height:auto; overflow:visible`); texto 11px `--muted`.
- Grade: `.ch-grid` tracejada `2 3` em `--border`; eixos/ticks `--border-strong`, `shape-rendering: crispEdges`.
- Linha: 1.8px, juntas/pontas redondas; área `fill-opacity .14` (empilhada `.5`); ponto com contorno `--panel`; cruzeta de hover tracejada `3 3`.
- Barras: `geometricPrecision`; marcador de referência tracejado `4 3`.
- **Barras horizontais** (`.ch-hb`): linha com rótulo (12.5/500) + valor (650) à direita + trilho de 6px (`--panel-3`) e preenchimento colorido; linha clicável com hover `--hover`.
- **Rosca** (`.ch-donut`): anel `--panel-3`, fatias com `stroke`, as demais ficam a 45% ao passar o mouse; centro com valor 20/650 e rótulo 11px; legenda em grade `9px | 1fr | auto | 42px`.
- **Legenda clicável** (`.ch-leg`): botão 12px; `off` → `--faint` + `line-through` e amostra a 35%.
- **Tooltip** (`.ch-tip`): título 650, linhas `amostra · nome · valor tabular`, total com `border-top: 1px solid currentColor`.
- **Vazio** (`.ch-empty`): texto 12.5px `--muted` centralizado.
- Carregando: esqueleto `.db-sk` (gradiente `--panel → --panel-2`, 1.3s).

## 5. Trace (linha do tempo de spans)

- Cabeçalho do run: título **serif 20px** (truncado, expansível), badge de status, metadados 12.5px, métricas `.tv-m`, faixa de erro (`.tv-runerr`: borda `--err` + `--err-soft`).
- Abas: `.tabs` no `.tv-tabbar` (abas de erro ficam `--err`).
- Corpo: `.split` com árvore/linha do tempo à esquerda e **detalhe do span** à direita (`.sd-*`), com faixa de erro (`.sd-err`), cabeçalho e blocos de entrada/saída.
- Barras de duração coloridas por `--kc`; erro `--err`; span aberto com listras `repeating-linear-gradient(135deg, …)`.

## 6. CLI (`src/frontend/cli/theme.py`)

Paleta de terminal (Rich), independente da web:

| Constante | Valor | Uso |
|---|---|---|
| `GRADIENT` | `#00e5ff #00b8ff #3d8bff #7a6cff #a855f7 #d946ef` | Degradê do banner por coluna (ciano → azul → violeta → magenta). |
| `USER_COLOR` | `#38bdf8` | Prompt/mensagens do usuário. |
| `AGENT_COLOR` | `#c084fc` | Respostas do agente. |
| `MUTED` | `grey50` | Texto secundário. |
| `ERROR_COLOR` | `#f87171` | Erros. |

A CLI **não** compartilha a identidade laranja da web. Se for unificar, parta de `--accent #d97757` / `--brand #c6613f`.
