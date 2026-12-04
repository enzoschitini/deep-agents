# 02 · Componentes

Catálogo do que já existe. Cada item traz: **para que serve**, **medidas e estados**, **classes** e, quando ajuda, **markup**. Os valores vêm do CSS em `src/frontend/web/chat/` (e do tracing quando indicado).

Convenções que valem para todos:
- Estados padrão: `:hover` → `--hover`; selecionado/atual → `--active` (listas, navegação) ou anel `--accent` (opções); `:disabled` → `opacity: .4` (botões) ou cores `--faint` + fundo `--hover`; foco → `outline: 2px solid var(--link)` (ver `03-patterns.md`).
- Elementos clicáveis são `<button type="button">` (o reset de `base.css` zera `background/border/padding`); links reais usam `<a>` com classe equivalente (`a.btn`, `a.icon-btn`).
- Ícone dentro de controle: `icon()`; o rótulo acessível fica em `aria-label` (e `title` quando só há ícone).

---

## 1. Ações

### 1.1 Botão (`.btn`)

Altura 32px · padding `0 14px` · raio 8px · borda `1px solid var(--line-strong)` · peso 500 · fundo transparente.

| Variante | Classe | Aparência |
|---|---|---|
| Secundário (padrão) | `.btn` | Contorno; hover `--hover`. |
| **Primário** | `.btn.btn-primary` | Fundo `--text`, texto `--bg`, sem borda (inverte no escuro). Hover `filter: brightness(.9)`. Desabilitado `opacity: .4`. |
| **Destrutivo (preenchido)** | `.btn.btn-danger` | Fundo `#c4372f`, texto branco (só em confirmação de exclusão). |
| Destrutivo (contorno) | `.btn.btn-outline-danger` | Texto `--err`; hover `--err-bg`. |
| Ghost | `.btn` + `.<prefixo>-ghost` (`border-color: transparent`) | Ação terciária em barra de topo. Confirmação em 2 cliques: `data-confirm="1"` → `color: var(--err); background: var(--err-bg)`. |
| Link | `a.btn` | `display:inline-flex; text-decoration:none; color: var(--text)`; `aria-disabled` → `pointer-events:none; opacity:.4`. |
| CTA grande | `.app-run` | `height: 36px; padding: 0 20px; radius: 10px` (com `.btn-primary`). |

Com ícone: `display:inline-flex; align-items:center; gap:6px` (as telas de app aplicam isso a `.btn` dentro de `.cw/.iw/.pw`).

```html
<button type="button" class="btn">Cancel</button>
<button type="submit" class="btn btn-primary">Save</button>
<button type="button" class="btn btn-danger">Delete</button>
```

Regras: um único primário por região; texto em **inglês**, verbo + objeto curtos ("Save", "Add files", "Run"); destrutivo sempre com confirmação (diálogo ou 2 cliques).

### 1.2 Botão de ícone (`.icon-btn`)

28×28px · raio 8px · cor `--muted` · `display:grid; place-items:center`. Hover e `[aria-expanded="true"]`: fundo `--hover`, cor `--text`. Variações de tamanho: `.chat-more` 24px, `.action` 24px (raio 6px, ícone 15px), `.kb-more` 36px, `.car-arrow` 36px circular. Sempre com `aria-label` + `title`. Helper: `iconButton(name, label, className, onClick)`.

Família semelhante (mesma receita, 28×28): `.tool-btn` (compositor), `.cf-tool`, `.cw-back` / `.iw-back` / `.pw-back` (voltar, ícone `chevron` com `rotate: 90deg`).

### 1.3 Enviar / executar (`.send`, `.cw-send`, `.iw-send`)

- Chat: quadrado 28px, raio 8px, fundo `--brand`, ícone branco (traço 2). Desabilitado: fundo `--hover`, ícone `--faint`. Ocupado (`.busy`): troca `i-send` por `i-stop`.
- Apps: **círculo 36px**, fundo `--text`, ícone `--bg`; hover `scale(1.06)`; desabilitado `opacity: .3`; executando (`.is-running`): ícone de parar + anel `2px solid var(--accent)` girando a `-4px`.

### 1.4 Chip / pílula clicável (`.chip`, `.cw-chip`, `.cf-chip`, `.ip-chip`)

Altura 26–32px · raio 8px (`.chip` de sugestão) ou `99px` (chips de canal/refino) · borda `1px solid var(--line-strong)` · texto `--text-2`, 12.5–13.5px.
Estados: hover `--hover`; **pressionado** `[aria-pressed="true"]` → borda `--accent` + fundo `color-mix(in srgb, var(--accent) 11%, var(--raised))` + texto `--text`. Variante "adicionar": borda tracejada que vira sólida quando ativa (`.cw-sources-chip`).

### 1.5 Botão fantasma em pílula (`.cw-ghost-btn`, `.iw-ghost-btn`)

Altura 28–30px · raio 99px · texto 13px/500 `--muted`; hover `--hover` + `--text`. Para ações do compositor ("Sources", "Attach").

### 1.6 Menu rápido de seleção de modelo (`.model-btn`)

Altura 28px · raio 8px · peso 440 · `--text-2`; mostra o nome (truncado) + `chevron` pequeno. `aria-busy="true"` gira o ícone.

---

## 2. Campos e controles de formulário

### 2.1 Input / select / textarea (`.set-input`, `.set-select`, `.set-textarea`)

Mesma base: raio 8px · borda `1px solid var(--line-strong)` · fundo `--raised` · texto `--text`.
- `input`/`select`: largura 260px (máx 100%), altura 36px, padding `0 10px`. Variante de página (`.kb-input`): altura 40px, padding `0 12px`.
- `textarea`: `display:block; width:100%; min-height:120px; padding:10px 12px; line-height:1.5; resize:vertical`.
- **Foco**: `border-color: var(--link); outline: 0` (campos de texto não usam o anel de 2px). Exceção: `select:focus-visible` também troca só a borda.
- `option`: `background: var(--overlay)`.
- Contador: `.set-counter` (12px, `--faint`, alinhado à direita). Erro de campo: `.kb-field-error` (14px, `--err`).
- Larguras nos painéis: `.cp-wide`/`.ip-wide`/`.pp-wide` (`width:100%`).

### 2.2 Campo "linha de configuração" (`.set-row`)

`display:flex; justify-content:space-between; gap:20px; padding:14px 0; border-bottom:1px solid var(--line)` (a última do grupo não tem borda). Esquerda: rótulo (`.set-label`, 500) + dica (`.set-hint`, 13px `--muted`). Direita: controle. `.stacked` empilha. Helpers: `group(title, ...rows)`, `row(label, hint, control, { stacked, labelFor })` em `js/ui/controls.js`.

### 2.3 Busca preenchida (`.apps-search`, `.kb-search`)

Altura 40px · raio 10px · fundo `--hover` · ícone e placeholder `--muted`; `:focus-within` → fundo `--active`, ícone/texto `--text`. Input interno sem borda, `outline:0`. O "x" nativo de `type=search` é escondido.

### 2.4 Switch (`.switch` + `toggle()`)

36×20px, trilho `99px` `--line-strong`, knob branco 16px com sombra; ligado: trilho `--chart`, knob desliza 16px. Nativo `input[type=checkbox][role=switch]` por cima (opacity 0) → acessível. Foco: anel de 2px `--link` no trilho. Sempre acompanhado de rótulo (`aria-label` ou texto vizinho).

### 2.5 Controle segmentado (`.segmented` + `segmented()`)

Trilho `--hover`, padding 2px, raio 9px; botões altura 28px, raio 7px, 13px, `--muted`. Selecionado `[aria-checked="true"]`: fundo `--raised`, texto `--text`, `box-shadow: 0 1px 3px var(--shadow), inset 0 0 0 1px var(--line)`. Semântica: `role="radiogroup"` + `role="radio"`. Em painéis largos use `.segmented { display:flex }` + botões `flex:1`.

### 2.6 Cartões de escolha (`.choices` / `.choice`)

Grade de 3 colunas (gap 12px), com miniatura (altura 76px, raio 10px, borda `--line-strong`) + nome (13px `--text-2`). Selecionado `[aria-checked="true"]`: `outline: 2px solid var(--chart); outline-offset: 1px`. Usado para Tema/Fonte (`.theme-preview`, `.font-preview`). Para novas opções visuais prefira o padrão de "opção de painel" abaixo.

### 2.7 Opção de painel selecionável (`.ip-ratio`, `.ip-style`, `.ip-model`, `.cp-tone`, `.cp-model`, `.cp-base`)

Botão/rótulo com borda `1px solid var(--line-strong)`, fundo `--raised`, raio 10px (12px para os mais altos), padding 7–12px; hover `--hover`; **selecionado**: borda `--accent`, fundo `color-mix(in srgb, var(--accent) 10%, var(--raised))` e `box-shadow: 0 0 0 1px var(--accent)`. Para múltipla escolha com checkbox nativo: `.cp-base:has(input:checked)`; checkbox `accent-color: var(--accent)`. Grades: razões 3 colunas, estilos/tons 2 colunas, modelos 1 coluna (nome + preço `--muted` 12px + dica 12.5px).

### 2.8 Slider (`input[type=range]`)

`accent-color: var(--accent)`, `flex:1`, ao lado de valor tabular (`.cp-value`, largura 42px, alinhado à direita, `--text-2`) e, abaixo, extremos (`.cp-ends`, 11.5px `--faint`).

### 2.9 Zona de soltar arquivo (`.kb-drop`)

`padding: 18px 20px; border: 1px dashed var(--line-strong); radius 14px; background: var(--side)`. `.is-over`: fundo `--hover` + borda `--link`. Ícone 24px `--muted`, texto principal + dica 14px `--muted`, link em `.kb-link` (`--link`, sublinhado, offset 2px).

---

## 3. Navegação

### 3.1 Sidebar

- Contêiner `.sidebar`: 288px, fundo `--side`, borda direita `--line`, `transition: width .18s`. Recolhida (`.app.collapsed`, só ≥ 821px): 52px, esconde `.side-label`, `.side-brand`, `.side-scroll`.
- Topo (44px): marca (serif 500 20px/20px + `.brand-mark` 1.2em que gira −6° no hover) e botão de recolher.
- `.side-item`: altura 32px, `gap 8px`, raio 8px, peso 440; ícone em quadro 24px (`.side-icon`); atalho `kbd` (11px `--faint`, aparece no hover). Atual: `[aria-current="page"]` → fundo `--active`. "New": `.new-badge` círculo 24px `--brand` com `+` branco.
- `.side-heading`: 12px/20px, peso 520, `--muted` (ex.: "Recents").
- Linha de conversa (`.chat-row`): hover/menu aberto `--hover`, atual `--active`; link de 32px truncado; botão "⋯" (`.chat-more`, 24px) aparece no hover/foco/menu aberto (sempre visível ≤ 820px).
- Conta (`.account`): rodapé com `border-top`, avatar circular 28px (`--text-2` com letra `--bg`), nome (500) e subtítulo (12px `--muted`).
- Móvel (≤ 820px): `position: fixed`, `transform: translateX(-100%)` → `none` com `.app.side-open`; `.scrim` `#0008`.

### 3.2 Barra de topo

- Chat: `.topbar` 44px, `padding: 0 12px`; botões "title" (`.title-btn`, 28px, peso 520, truncado, chevron `--muted`) e seletor de agente (`.agent-btn`, 32px, peso 560).
- App/tracing: **56px** com `border-bottom: 1px solid var(--line)`: voltar (28px) + badge 32px + bloco título (nome 560 + subtítulo 12px `--muted`) + espaçador + ações (`.btn` ghost + primário).

### 3.3 Abas

- **Sublinhadas** (painéis direitos `cp-tab`/`ip-tab`/`pp-tab`; `po-tab` na gaveta; `.tab` no tracing): altura 34–36px, padding `0 12px`, `--muted`, peso 500; atual `[aria-selected="true"]` → `--text` + `border-bottom: 2px solid var(--text)`; a barra tem `border-bottom: 1px solid var(--line)` e a aba `margin-bottom: -1px`.
- **Navegação lateral de configurações** (`.set-tab`): altura 34px, raio 8px, ícone + rótulo; atual `[aria-current="page"]` → `--active`, peso 520. Em ≤ 820px vira linha rolável sem ícones.
- Contagem na aba (tracing `.tab .n`): pílula `--active` 12px; em erro, `--err` com texto `--bg`.

### 3.4 Voltar e migalhas

- `.apps-back`/`.kb-back`: botão de texto 32px, 15px, raio 8px, chevron rodado 90°, margem `-4px` à esquerda (alinha o ícone com a coluna).
- Tracing: `.crumbs` (links `--muted` 440, separador `--faint`, atual 560).

### 3.5 Carrossel (`.car`)

`.car-view` raio 16px, borda `--line`, fundo `--side`; trilho com `transform: translateX` (0.35s); setas circulares 36px (`--overlay`, borda `--line-strong`, sombra) que só aparecem em hover/foco (sempre em `hover:none`); legenda: título 16/600 + texto `--text-2` (máx 60ch); pontos: 8px `--line-strong`, atual vira barra de 22px `--text`. Teclado: setas ← →; `outline` de foco no `.car-view`.

---

## 4. Overlays

### 4.1 Menu suspenso (`.menu`, classe `Menu`)

`position: fixed; z-index: 50`; largura mín 200 / máx `min(340px, 100vw − 16px)`; padding 6px; raio 12px; fundo `--overlay`; borda `--line`; sombra `0 8px 28px`; animação `appear .12s`.
Itens (`.menu-item`): altura mín 32px, padding `6px 10px`, raio 8px, ícone 16px `--muted`, texto + dica (`.menu-item-hint` 12px `--muted`). Hover/foco: `--hover`. Check: `.menu-check` (`--link`). Perigoso: `.menu-item.danger` (texto/ícone `--err`; hover `--err-bg`). Título de grupo `.menu-title` (12px/520 `--muted`) e separador `<hr>` (`border-top: 1px solid var(--line); margin: 6px 4px`).
API: `menu.open(anchorEl, [{label, icon, hint, checked, danger, separator, title, onSelect}])`. Fecha em clique fora, Esc, resize; foca o primeiro botão; marca o gatilho com `aria-expanded`.

### 4.2 Diálogo (`<dialog class="dialog">`, classe `Dialog`)

Largura `min(420px, 100vw − 24px)` · padding 20px · raio 16px · fundo `--overlay` · borda `--line` · sombra `0 24px 60px #0006` · `::backdrop #0007` · `appear .14s`. Título `h2` 17/600, texto `--text-2`, ações à direita (`.dialog-actions`, gap 8px: cancelar `.btn`, confirmar `.btn-primary` ou `.btn-danger`). Entrada de texto: 38px, raio 8px, borda `--line-strong`, fundo `--bg`, foco → `--link`.
API: `dialog.confirm({title, text, okLabel, danger})` → boolean; `dialog.prompt({title, text, okLabel, value})` → texto ou `null`. Esc/Cancelar resolvem cancelamento; foco inicial: "Cancel" em confirmação, texto selecionado em prompt.
Variantes: **busca** (`.search-dialog`, 640px, `margin-top: 12vh`, cabeçalho de 52px com input sem borda, resultados `max-height: min(50vh, 420px)`, item atual `aria-selected` → `--hover`); **agente** (`.agent-dialog`, 860×640 máx, 2 colunas `260px | 1fr`; modo detalhes 620px; abaixo de 640px empilha).

### 4.3 Toast (`.toast`, classe `Toast`)

Fixo no topo central (`top: 16px; left: 50%`), `z-index: 60`, máx 480px, padding `10px 16px`, raio 10px, `--overlay`, borda `--line`, sombra `0 8px 28px`, `appear .18s`. Dura 4s, um por vez, `role="status"`. Mensagens curtas, sem pontuação final obrigatória; erros usam o mesmo toast (tracing: `.toast.err` com texto `--err`).

### 4.4 Painel de arquivo (`.file-panel`)

Lateral direita `clamp(360px, 46vw, 820px)`, fundo `--side`, borda esquerda. Cabeçalho 48px (`h2` 14/520 truncado + metadado 12px), ferramentas com segmented ("Preview/Source"). Corpo conforme tipo: `iframe` (fundo `#fff`), fonte (`--code`, mono 13/1.6), tabela (cabeçalho fixo), documento (padding 24px 32px). Rodapé `.file-note` 12.5px `--muted`. < 1100px vira tela cheia (`z-index: 40`).

### 4.5 Lightbox (`.il`)

Camada escura (`#05050ad9` + `backdrop-filter: blur(10px)`), imagem centrada com raio 12 e sombra grande, setas circulares 44px translúcidas, rodapé em degradê (`transparent → #000a`) com prompt (serif 17px, 2 linhas) + metadado + botões translúcidos. Teclado: ← → Esc.

### 4.6 Popover de quadro (`.pb-popover`)

`position:absolute; z-index:20; min-width:168px; padding:6px; raio 12px; fundo --overlay; borda --line-strong; sombra 0 8px 28px`. Itens como `.menu-item` (6px 8px, raio 8px).

### 4.7 Tooltip

Chart tooltip (`.chart-tip`): `--overlay`, borda `--line`, raio 8px, 12.5px, sombra `0 4px 14px`, `pointer-events:none`. Tracing: `.tip` (mesma receita, `z-index: 1000`, máx 360px).

---

## 5. Superfícies e conteúdo

### 5.1 Cartão

Três famílias — escolha pela **função**:

| Família | Receita | Quando |
|---|---|---|
| **Embutido** | fundo `--side`, borda `1px solid var(--line)`, raio 12–14px, padding 6–20px | Blocos de informação dentro de uma página (`app-card-box`, `kb-file-list`, `cf-body`). |
| **Elevado** | fundo `--raised`, borda `--line-strong` (ou `--line`), sombra `0 2px 10px var(--shadow)`, raio 14–16px | Itens "de conteúdo" que o usuário manipula (rascunho `cf-card`, cartão de imagem, nó, opção). |
| **Contorno** | só `1px solid var(--line)`, sem fundo, raio 12px | Itens de lista densa (`.tile`, `.agent-items li`, `.file-card`, timeline). |

Clicável com elevação: `transition: translate .15s, box-shadow .15s, border-color .15s` e hover `translate: 0 -3px; border-color: var(--line-strong); box-shadow: 0 8px 22px var(--shadow)` (`.cf-starter`, `.ic-suggestion`).

### 5.2 Tile de métrica (`.tile`)

`padding: 14px 16px; border: 1px solid var(--line); radius 12px`. Rótulo 13px `--muted`; valor **28px/600**, `line-height 1.25`; detalhe 12.5px `--muted`. Grade `repeat(2, 1fr)` gap 12 (1 coluna ≤ 560px). Tracing: `.kpi` (26px) com delta colorido.

### 5.3 Lista de entidades (`.app-row`, `.kb-row`)

Linha: badge/ícone 46px à esquerda + corpo (nome 16/500, resumo `--text-2` lh 1.4, meta 14px `--muted`), `gap: 16px`, `padding: 14px 12px; margin: 0 -12px; radius 12px; hover --hover`. Título de seção acima (17/600, `margin-bottom: 14px`).

### 5.4 Fatos chave-valor (`.app-fact`)

Caixa embutida (`.app-card-box`, `padding: 6px 20px`) com linhas em grade `140px | 1fr`, `gap 16px`, `padding 14px 0`, separadas por `border-top`. `dt` `--muted`; `dd` normal; código `13px mono` em pílula `--active`. ≤ 820px: 1 coluna.

### 5.5 Tags e etiquetas

- **Tag** (`.app-tag`): padding `5px 12px`, raio 8px, fundo `--active`, 14px.
- **Pílula** (`.agent-pill`): altura 18px, raio 9px, `--hover` + `--muted`, 11/560.
- **Etiqueta de linha** (`.cf-label`): `1px 8px`, raio 99px, `--hover` + `--text-2`, 12px.
- **Tipo de arquivo** (`.kb-file-type`): mono 12px, `2px 6px`, raio 6px, `--active`, centralizado.
- **Contador** (`.agent-count`): `0 6px`, raio 8px, `--hover`, 11px.
- **Badge semântico (tracing)**: ver `04-tracing.md`.

### 5.6 Status

- Pílula de resultado (`.po-status`): `2px 10px`, raio 99px, 13/500; `is-ok` → fundo `color-mix(in srgb, var(--ok) 16%, transparent)` + texto `--ok`; `is-bad` → `--err-bg` + `--err`.
- Status inline (`.kb-status`): 14px, `is-done` `--ok`, `is-busy` `--muted` + spinner.
- Fase (`.cf-phase`): bolinha 8px + texto; `done` (verde, `--muted`), `now` (laranja pulsando, `--text`/500), pendente (`--faint`, anel vazio).

### 5.7 Avatar e badge

- **Conta**: círculo 28px (sidebar) / 56px (configurações), fundo `--text-2`, letra `--bg`, peso 600; com foto: `object-fit: cover`.
- **Agente** (`.agent-badge`): quadrado 24px, raio 8px, fundo `--accent`, inicial branca 12/650; grande 40px/raio 12/18px.
- **Aplicação** (`appIcon`): ver `01-foundations.md §9.1`.
- **Fonte/origem** (`.source`): pílula 26px, raio 99px, borda `--line`, badge circular 18px com a inicial (10/600, maiúscula, fundo `--active`) + domínio truncado (máx 260px).
- **Arquivo** (`.file-card`): largura `min(100%, 420px)`, raio 12px, borda `--line`, fundo `--raised`; badge 40px `--hover`; nome 520 truncado + meta 12px.

### 5.8 Estados vazios e avisos

- **Vazio de lista** (`.apps-empty`, `.kb-empty`, `.usage-empty`): `padding: 40px 16px; text-align:center; color: var(--muted); border: 1px dashed var(--line-strong); radius 12px`.
- **Aviso/notice** (`.apps-notice`, `.kb-notice`): igual, com `h2` 16/600 em `--text` e `p` `--muted` (botão de ação abaixo, `margin-bottom: 16px`).
- **Vazio de tela de app** (`.cf-empty`, `.ic-empty`): orbe de marca (conic-gradient desfocado + logo respirando) + título serif 32px + texto `--muted` (máx 460–520px) + sugestões clicáveis em grade.
- **Erro inline** (`.error`): `padding: 10px 14px; radius 12px; background: var(--err-bg); color: var(--err)`, texto + ação ("Retry") à direita. Lista de erros de upload: `.kb-errors` (14px, mesma cor).
- **Nota** (`.note`): 13px `--muted`; **disclaimer**: 12px `--faint` centralizado.

### 5.9 Tabela

- **Pequena de configuração** (`.set-table`): `font-size 13px`, tabular, células `padding: 9px 12px 9px 0`, borda inferior `--line`, números à direita, primeira coluna à esquerda, cabeçalho `--muted`/500.
- **De conteúdo** (`.answer table`, `.file-table table`): cabeçalho 600 com borda `--line-strong`; arquivo: cabeçalho `sticky; top: 0; background: var(--overlay)`, bordas verticais.
- **Tracing** (`table.t`): contêiner `.table-wrap` (borda, raio 12), cabeçalho `sticky`, linhas clicáveis com hover `--hover` e selecionada `--active`.
- Sempre `font-variant-numeric: tabular-nums` e rolagem horizontal em contêiner (`overflow-x:auto`).

### 5.10 Código

- **Bloco** (`.code-block`): raio 12px, fundo `--code`, borda `--line`; cabeçalho de 12px `--muted` com linguagem + botão de copiar; `pre` mono 14px / 22.75px, padding `10px 14px 14px`, `overflow-x:auto`.
- **Inline**: `font: 13.5px var(--mono); padding: 1px 4px; radius: 4px; background: var(--hover)`.
- **JSON colorido** (`.pj-*`): chave `--text`/500, string `--ok`, número `--chart`, booleano `--brand`, nulo `--faint`.
- **Prompt/pré de painel**: `--code`, borda `--line`, raio 10px, mono 12px/1.5, `max-height: 240px`.
- **Copiar** (`copyButton(label, getText)`): `copy` → `check` (ok) ou `x` (falha) por 1,5s.

### 5.11 Conteúdo de resposta (`.answer`)

Markdown renderizado (marked + DOMPurify) em `font: 400 var(--answer-size)/1.5 var(--answer-font)`.
- Espaço vertical: parágrafo/lista/citação/tabela/código `margin: 11px 0 0`; títulos `margin: 22px 0 0`, `line-height 1.3`, peso 600 (`h1 1.35em`, `h2 1.22em`, `h3 1.1em`, `h4–h6 1em`).
- Listas `padding-left: 30px`, itens `margin-top: 6px; padding-left: 6px`.
- Links `--link`, `text-underline-offset: 3px`, `text-decoration-thickness: 1px`.
- Citação: `border-left: 3px solid var(--line-strong)`, `--text-2`, recuo 14px.
- `hr`: `border-top: 1px solid var(--line)`, `margin: 22px 0 11px`.
- Tabela: 14.5px, células `padding: 8px 12px 8px 0`, alinhamento `align=`.

### 5.12 Mensagens (chat)

- **Usuário**: balão `--user`, raio 12px, `padding 12px 16px`, máx `min(85%, 640px)`, 15px/1.4, alinhado à direita. Nos apps: raio `18px 18px 6px 18px`, máx 82%.
- **Assistente**: sem balão, texto direto na coluna, avatar `.mark` 22px abaixo da última resposta (pulsa trabalhando).
- **Ações** (`.actions`): linha de botões 24px (copiar, tentar de novo…) + métricas mono 11px `--faint`; ocultas até o hover da mensagem (visíveis na última resposta e em `hover:none`).
- **Edição** (`.editor`): caixa `--raised`, raio 14px, borda `--line-strong`, textarea 15px/21px.

### 5.13 Linha do tempo de raciocínio (`.timeline`)

Cabeçalho clicável (14px `--muted`, chevron `-90°` fechado); em execução o título tem **shimmer** de texto. Corpo: borda `--line`, raio 12px, `padding: 8px 12px`. Passos (`.step`, altura mín 30px): ícone 20px · nome (520 `--text-2`) · rótulo truncado · tempo mono 11px `--faint` · estado (✓ `--ok`, ✕ `--err`, spinner 12px). Filhos recuados com guia vertical (`border-left: 1px solid var(--line)`, `margin-left: 9px`, `padding-left: 18px`). Itens `data-vis="secondary"` só aparecem com `body.show-details`. "Dobras" (`<details class="fold">`) para texto de raciocínio em serifa 14px/1.55.

---

## 6. Feedback de carregamento

| Padrão | Receita | Quando |
|---|---|---|
| **Spinner** | `.spinner` 12px (timeline) / `.kb-spinner` 14px: círculo `2px solid var(--line-strong)` com topo `--text-2`, `spin .8s linear infinite` | Operação curta e indeterminada. |
| **Marca trabalhando** | `.mark.working` (pulso + piscar) / `brandAvatar(true)` | A IA está respondendo. |
| **Shimmer de texto** | `background-clip: text` com gradiente `--muted → --text → --muted` | Título de etapa em execução. |
| **Esqueleto** | `.cf-line` (barras 11px com gradiente `--hover/--active`, `animation-delay` por `--i`) ou `.db-sk` | Conteúdo estrutural previsível. |
| **Barra de progresso** | trilho 3px `--line`, preenchimento com gradiente da marca, `transform: scaleX()` `.14s linear`; rótulo `NN%` 12.5px tabular | Geração simulada com fases. |
| **Fases** | lista `.cf-phases` (ver 5.6) | Fluxos com etapas nomeadas. |
| **Aurora de imagem** | `.ic-aurora` (4 radiais com blur) + shimmer + `.ic-twinkle` | Geração de imagem. |

Regra: sempre dê **uma saída** (botão Stop/Esc) quando a operação passa de ~1s.

---

## 7. Gráficos (web)

Feitos em HTML/CSS puros (`js/views/settings/chart.js`, `settings.css`), sem biblioteca:
- Barras verticais: `.chart-plot` altura 180px com padding esquerdo de 72px para o eixo Y; linhas de grade 1px `--line` com rótulos 11px `--muted` tabulares; colunas com gap 2px, barra `--chart` (raio `4px 4px 0 0`, máx 24px); hover da coluna `--hover` e tooltip.
- Eixo X: 11px `--muted`, `space-between`.
- Medidor (`.meter`): 4px, raio 99px, `--hover` com preenchimento `--chart`.
- Tabela de dados escondida em `<details class="usage-data">`.
O tracing tem um conjunto SVG completo (linha, área, barra, rosca, legenda): ver [04-tracing.md](04-tracing.md).

---

## 8. Quadro de nós (Parser)

Componentes específicos do editor visual (`apps/parser/parser.css`):
- **Quadro** `.pb-board`: fundo `--side` com pontos `radial-gradient` (`--dotc` 18% preto / 18% branco; grade 24px, ponto 1.4px), `cursor: grab`, `touch-action: none`.
- **Nó** `.pb-node`: 236×64px, raio 14px, `--raised`, borda `--line-strong`, sombra repouso; selecionado: borda `--tone` + anel `0 0 0 3px color-mix(in srgb, var(--tone) 28%, transparent)`; arrastando: sombra grande, `z-index: 5`; alvo: anel `--accent`.
- **Glifo do nó** `.pb-glyph`: 36px (26px `-sm`), raio 10px, mono 600 13px, fundo `color-mix(in srgb, var(--tone) 18%, transparent)`, texto `--tone`. `--tone` é definida por tipo de nó (paleta de categorias).
- **Aresta** `.pb-edge`: traço `--line-strong` 1.8px; quente (`.is-hot`) `--accent`.
- **Botão "+"** `.pb-add`: círculo 26px à direita do nó; só visível em hover/seleção/foco; hover vira `--accent` com ícone branco.
- **Paleta** (148px) e **zoom** (barra de 30px): cartões `--raised` com sombra repouso, `z-index: 10`.
- **Gaveta de resultado** `.po-dock`: `left: 292px; right: 16px; bottom: 16px; max-height: 52%`, `--raised`, raio 14px, abas + corpo rolável.
Não reutilize isto fora de um editor de grafos; para outras telas use o padrão de workspace de `03-patterns.md`.

---

## 9. Vitrine (arte SVG de aplicação)

Cada app tem `showcase.css` com classes de SVG que **seguem o tema**: prefixos `ps-` (Parser), `kc-` (Content) e equivalentes (Images). Vocabulário comum:

| Classe | Estilo |
|---|---|
| `*-bg` | `fill: var(--side)` |
| `*-card` | `fill: var(--raised); stroke: var(--line-strong)` |
| `*-line` | traço/preenchimento `--line-strong` |
| `*-t` / `*-h` / `*-m` / `*-s` | texto: normal 13/500, título 14/600, apoio `--muted` 12, secundário `--text-2` 12 |
| `*-mono` | `font: 12px var(--mono); fill: var(--text-2)` |
| `*-pick` | destaque: `fill: color-mix(accent 12%, raised); stroke: var(--accent)` |
| pílulas ok/erro | `color-mix(ok 16%)`, `--err-bg` |

Blocos de texto da vitrine: passos numerados (`.ps-step` com círculo `--brand` 28px), tipos (`.ps-type`) e usos (`.ps-use`) em cartões `--side` de raio 12–14px; grade 2 colunas (1 ≤ 820px).
