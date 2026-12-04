# 05 · Criando algo novo

Guia para quem precisa **adicionar uma tela, componente ou aplicação sem ter um padrão pronto à frente**. Leia na ordem: decisão → regras → receitas → checklist.

## 1. Árvore de decisão

```
Preciso de…
├ uma cor?            → token existente (01 §1). Não achou? É estado semântico (ok/err) ou categoria (paleta de 5)? Senão, não crie.
├ um tamanho de fonte → escala da 01 §2.2. Nada "entre" dois valores.
├ um botão?           → .btn (+ .btn-primary / .btn-danger) ou .icon-btn. Nunca estilize <button> do zero.
├ um campo?           → .set-input/.set-select/.set-textarea; toggles com toggle(), grupos com segmented().
├ um overlay?         → menu: Menu · confirmação/texto: Dialog · aviso: Toast · lateral: painel 340px. Nada de modal próprio.
├ uma lista?          → linha de entidade (02 §5.3) ou tabela (02 §5.9).
├ uma tela de produto → padrão de workspace (03 §6), copiando apps/images/.
└ um ícone?           → reutilize do sprite (01 §9); se faltar, 1 <symbol> novo de traço.
```

## 2. Regras que nunca mudam

1. **Só tokens.** Nada de `#hex`, `rgb()`, `black`, `white` em CSS de tela (exceções: 01 §1.6). Sombras usam `var(--shadow)`. Misturas usam `color-mix(in srgb, var(--accent) N%, <base>)`.
2. **Claro e escuro de graça**: se só usa tokens, funciona nos dois temas. Teste os dois (`data-theme`) e o automático.
3. **Translucidez para estados**: hover `--hover`, atual `--active`, borda `--line`/`--line-strong`.
4. **Acento é raro.** Laranja só em seleção, foco do compositor, progresso, avatar. Nada de botão primário laranja: o primário do produto é `--text` sobre `--bg` (preto/branco).
5. **Um primário por região**; ações destrutivas pedem confirmação.
6. **Raios da lista** (8 / 10–12 / 14–16 / 99 / 50%). Raio externo = interno + padding.
7. **Escala de espaçamento** (01 §3). Gap padrão 8px; entre seções 36–40px.
8. **Serifa para voz, sans para ferramenta.** H1 e texto de leitura em serifa; controles/dados em sans; números tabulares.
9. **Foco visível, `aria-*` e teclado** em todo controle (03 §10). Nada que só apareça no hover.
10. **Animação curta e com `prefers-reduced-motion`.**
11. **Sem build, sem CDN, sem script inline, sem dependência nova.** JS em módulos ES; CSP `script-src 'self'`. DOM via `el()`; **nunca `innerHTML` com dado dinâmico** (markdown passa por DOMPurify).
12. **Texto da UI em inglês**; comentários/docstrings em português; identificadores em inglês.

## 3. Convenção de nomes

- Classes **kebab-case**, com **prefixo de 2 letras por tela/módulo** (evita colisão, pois o CSS é global):

| Prefixo | Módulo |
|---|---|
| `side-`, `chat-`, `account-` | Sidebar |
| `composer`, `send`, `tool-btn`, `chip`, `chips` | Compositor do chat |
| `message`, `bubble`, `answer`, `timeline`, `step`, `source` | Conversa |
| `menu-`, `dialog`, `search-`, `toast`, `btn-` | Overlays e botões globais |
| `set-` | Configurações (e campos reutilizados por todos) |
| `apps-`, `app-`, `car-` | Catálogo/detalhe de aplicações e carrossel |
| `kb-` | Knowledge |
| `agent-` | Seletor/diálogo de agente |
| `file-` | Painel e cartões de arquivo |
| `pw/pb/pp/po/pj/ps` | Parser (tela / quadro / painel / saída / JSON / vitrine) |
| `iw/ic/ip/il` | Image Studio (tela / conversa / painel / lightbox) |
| `cw/cf/cp/kc` | Content Studio (tela / conversa e rascunhos / painel / vitrine) |
| `db/rv/sv/tv/sd/ms/rt/pm/dx/ch` | Views do tracing |

- Estado: `is-<estado>` (`is-over`, `is-fresh`, `is-running`, `is-hot`, `is-panel-open`) ou atributo ARIA (`[aria-selected]`, `[aria-pressed]`, `[aria-checked]`, `[aria-current]`, `[aria-expanded]`, `[aria-busy]`). Prefira o atributo ARIA quando ele já expressa o estado.
- Variantes por classe composta: `.btn.btn-primary`, `.agent-badge.agent-badge-lg` / `.app-badge-lg` (sufixo `-lg`, `-sm`).
- Dados do JS no DOM: `data-*` (`data-view`, `data-panel`, `data-mode`, `data-count`, `data-confirm`, `data-vis`).
- Variáveis locais de componente: `--tone`, `--c`, `--i` (índice p/ atraso escalonado), `--ar` (proporção), `--x/--y/--s/--d`. Declare no elemento, use no CSS do componente.
- Um arquivo CSS por tela (`apps/<id>/<id>.css`), carregado sob demanda por `registry.js`. CSS global só em `styles/`.

## 4. Helpers JavaScript

| Helper | Arquivo | Uso |
|---|---|---|
| `el(tag, props, ...children)` | `js/ui/dom.js` | Cria nós. `props`: `class`, `text`, `onclick`/`on*`, atributos; ignora `false/null/undefined`; filhos falsy são ignorados. |
| `icon(name, className?)` | idem | `<svg class="icon"><use href="#i-name"/></svg>`, `aria-hidden`. |
| `iconButton(name, label, className, onClick)` | idem | Botão só-ícone com `aria-label` e `title`. |
| `byId(id)` | idem | `getElementById`. |
| `group`, `row`, `toggle`, `segmented` | `js/ui/controls.js` | Estrutura e controles de configuração. |
| `Menu` / `Dialog` / `Toast` | `js/ui/menu.js`, `dialog.js`, `toast.js` | Overlays únicos já presentes no `index.html` (`#menu`, `#dialog`, `#toast`). |
| `copyButton(label, getText, className)` | `js/ui/clipboard.js` | Copiar com feedback. |
| `appIcon(id, name)`, `logoMark()`, `brandAvatar(busy)` | `js/views/app_icon.js`, `brand_avatar.js` | Ícone de aplicação, marca, avatar da IA. |
| `logger(nome)` | `js/core/log.js` | Log com prefixo; use em `catch`. |
| `Appearance` | `js/core/theme.js` | Tema/fonte/tamanho; não escreva `data-theme` à mão. |

Padrão de classe de tela: `export default class Workspace { constructor({ id, name, service, onBack, menuButton, notify }); mount(parent); destroy(); }`.

## 5. Receitas copiáveis

### 5.1 Linha de lista clicável

```css
.x-row { display: flex; align-items: flex-start; gap: 16px; padding: 14px 12px; margin: 0 -12px; border-radius: 12px; text-align: left; transition: background .12s; }
.x-row:hover { background: var(--hover); }
.x-row-name { font-size: 16px; font-weight: 500; }
.x-row-summary { color: var(--text-2); line-height: 1.4; }
.x-row-meta { color: var(--muted); font-size: 14px; }
```

### 5.2 Cartão elevado com hover

```css
.x-card { display: flex; flex-direction: column; border-radius: 14px; background: var(--raised); border: 1px solid var(--line); transition: translate .15s, box-shadow .15s, border-color .15s; }
.x-card:hover { translate: 0 -3px; border-color: var(--line-strong); box-shadow: 0 8px 22px var(--shadow); }
```

### 5.3 Opção selecionável (radio visual)

```css
.x-opt { border-radius: 10px; border: 1px solid var(--line-strong); background: var(--raised); text-align: left; transition: border-color .12s, background .12s; }
.x-opt:hover { background: var(--hover); }
.x-opt[aria-checked="true"] { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 10%, var(--raised)); box-shadow: 0 0 0 1px var(--accent); }
```
```js
el("button", { type: "button", role: "radio", "aria-checked": String(selected), class: "x-opt", onclick }, …)
```

### 5.4 Chip alternável

```css
.x-chip { display: inline-flex; align-items: center; gap: 6px; height: 26px; padding: 0 10px; border-radius: 99px; border: 1px solid var(--line-strong); font-size: 12.5px; color: var(--text-2); }
.x-chip:hover { background: var(--hover); color: var(--text); }
.x-chip[aria-pressed="true"] { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 11%, var(--raised)); color: var(--text); }
```

### 5.5 Estado vazio

```css
.x-empty { padding: 40px 16px; text-align: center; color: var(--muted); border: 1px dashed var(--line-strong); border-radius: 12px; }
```

### 5.6 Painel lateral off-canvas

```css
.x-panel { width: 340px; flex: none; display: flex; flex-direction: column; min-height: 0; border-left: 1px solid var(--line); background: var(--bg); }
@media (max-width: 900px) {
  .x-panel { position: absolute; z-index: 30; right: 0; top: 56px; bottom: 0; width: min(340px, 100%); translate: 100% 0; transition: translate .2s; box-shadow: -8px 0 24px var(--shadow); }
  .x.is-panel-open .x-panel { translate: 0 0; }
}
```

### 5.7 Compositor de app

```css
.x-composer { max-width: 820px; margin: 0 auto; border-radius: 22px; background: var(--raised); border: 1px solid var(--line-strong); box-shadow: 0 2px 14px var(--shadow); transition: border-color .15s, box-shadow .15s; }
.x-composer:focus-within { border-color: color-mix(in srgb, var(--accent) 70%, var(--line-strong)); box-shadow: 0 0 0 4px color-mix(in srgb, var(--accent) 16%, transparent), 0 2px 14px var(--shadow); }
.x-input { display: block; width: 100%; min-height: 28px; padding: 16px 18px 6px; border: 0; outline: 0; resize: none; background: transparent; color: var(--text); font-size: 15.5px; line-height: 1.5; }
.x-input::placeholder { color: var(--faint); }
```

### 5.8 Estados semânticos

```css
.x-ok  { background: color-mix(in srgb, var(--ok) 16%, transparent); color: var(--ok); }
.x-bad { background: var(--err-bg); color: var(--err); }
```

### 5.9 Barra de topo de tela

```css
.x-top { height: 56px; flex: none; display: flex; align-items: center; gap: 10px; padding: 0 16px; border-bottom: 1px solid var(--line); }
.x-name { font-weight: 560; }
.x-sub { font-size: 12px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
```

## 6. Receita: nova aplicação simulada

O projeto tem uma skill dedicada: **`simulated-app`** (`.claude/skills/simulated-app/SKILL.md`). Em resumo:

1. Pasta `src/frontend/web/chat/apps/<id>/` com `workspace.js`, `<id>.css` (prefixo de 2 letras), `state.js` (`localStorage` `deep_agents.apps.<id>`), `simulate.js` (único ponto de troca para o backend), `panel.js` e `showcase.js` + `showcase.css`.
2. Registro em 4 pontos: `apps/registry.js` (`WORKSPACES` e `SHOWCASES`), `src/applications/catalog.py`, glifo/cor em `js/views/app_icon.js`, símbolos novos (se precisar) em `index.html`.
3. Entregar: estado vazio com sugestões, carregando com fases/progresso, parar (Stop/Esc), erro amigável, confirmação em 2 cliques, atalhos, foco, `aria-label`, responsivo, `prefers-reduced-motion`.
4. Verificar com `node --check` nos módulos e abrir de verdade (`python -m src.frontend.web.server --port 5000` → `#applications`).

## 7. Checklist de revisão (cole no PR)

**Tokens e tema**
- [ ] Nenhuma cor literal (fora da lista 01 §1.6); sombras com `var(--shadow)`.
- [ ] Conferi nos temas claro, escuro e automático.
- [ ] Fonte/tamanho/peso da escala; números com `tabular-nums`.

**Estrutura**
- [ ] Reusei `.btn`, `.icon-btn`, `.set-*`, `Menu`, `Dialog`, `Toast`, `el()`/`icon()`.
- [ ] Classes com prefixo próprio; estados com `is-*` ou `aria-*`.
- [ ] Espaçamentos da escala; raios da lista.

**Estados**
- [ ] Vazio, carregando, erro e (se houver) desabilitado/bloqueado.
- [ ] Confirmação em ações destrutivas; saída (Stop/Esc) em operações > 1s.

**Acessibilidade e responsividade**
- [ ] Foco visível; navegação por teclado; `aria-label` em botões de ícone; roles em switch/radio/aba/menu.
- [ ] Nada só no hover (há foco e `hover: none`).
- [ ] `prefers-reduced-motion` tratado.
- [ ] 900 / 820 / 640 / 560px verificados; sem largura fixa em conteúdo fluido.
- [ ] Texto da UI em inglês, curto, sem ponto em rótulos.

**Segurança e execução**
- [ ] Sem `innerHTML` com dados; sem script inline; sem dependência nova.
- [ ] Simulação declarada ("Preview · … simulated in your browser").

## 8. Dívidas conhecidas (candidatos a limpeza)

Não bloqueiam nada, mas é bom saber antes de copiar:

1. **Barras de topo de aplicação duplicadas**: `pw-top/iw-top/cw-top` (e `-back/-badge/-title/-name/-sub/-ghost/-panel-btn`) têm CSS idêntico em três arquivos. Extrair para um `styles/workspace.css` com prefixo comum e deixar o prefixo da app só para o que é específico.
2. **Painéis direitos duplicados**: `pp-/ip-/cp-` repetem abas, campos, rótulos, slider, switch e opções. Mesma extração.
3. **Catálogo duplicado**: `apps-*` e `kb-*` (toolbar, busca, linha, hero, corpo, voltar, vazio) são clones; `knowledge.css` poderia reusar `apps-*`.
4. **Tokens do tracing copiados à mão** de `tokens.css`; qualquer ajuste de cor precisa ser repetido. Aliases antigos (`--panel`, `--border`…) ainda estão em uso.
5. **Cores literais** que poderiam ser tokens: `#c4372f` (`.btn-danger`), paleta de 5 cores de categoria (duplicada em JS e CSS), gradiente da marca (`#d97757, #a3689b, #6a9bcc`, repetido em 4 lugares).
6. **Tokens ausentes**: não existem tokens de espaçamento, raio, tipografia, duração ou z-index; hoje são valores repetidos no CSS. Se for formalizar, sugestão: `--r-sm: 8px; --r-md: 12px; --r-lg: 16px; --r-pill: 99px`, `--dur-fast: .12s; --dur: .18s`, `--z-menu: 50`, etc., sem mudar valores.
7. **Alvos de toque** de 24–28px e `--faint` com contraste baixo (01 §1.7).
8. **Sprite**: `i-clock` está sem espaço antes de `viewBox` no `index.html` (`<symbol id="i-clock"viewBox=…>`); funciona no parser HTML, mas vale corrigir.
9. **Nomes mistos** `data-theme`/`data-font`/`data-size` no `:root`: o atributo é removido quando é o valor padrão (comportamento esperado, mas não óbvio).
