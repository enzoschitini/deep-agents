# 03 · Padrões

Como os [componentes](02-components.md) se combinam em telas e comportamentos. Se for criar uma tela nova, comece aqui: quase sempre ela é uma **variação de um destes padrões**.

---

## 1. Shell do app

```
┌──────────┬───────────────────────────────────────────────┬──────────┐
│ sidebar  │ .main[data-view][data-panel]                  │ file     │
│ 288/52px │  ├ chat:   topbar 44 · scroll>column · dock   │ panel    │
│          │  └ página: .settings | .apps | .kb            │ (opcional)│
└──────────┴───────────────────────────────────────────────┴──────────┘
```

- Uma única página (SPA sem framework). A navegação alterna **atributos de dados** em `.main`: `data-view="home|chat"` e `data-panel="settings|applications|knowledge"`. O CSS de cada painel esconde `.topbar`, `.scroll` e `.dock` (`.main[data-panel="x"] > .topbar, … { display: none; }`).
- Páginas (`.apps`, `.settings`, `.kb`) têm `flex: 1; min-height: 0; overflow-y: auto` — **a rolagem é da página, não do `body`** (`body { overflow: hidden }`).
- Altura: `.app { height: 100dvh }`.
- Hash routing (`#applications`, `#settings`…); o item atual da sidebar recebe `aria-current="page"`.
- Atalhos globais: `Ctrl/⌘+K` busca, `Ctrl/⌘+Shift+O` nova conversa; nos compositores, Enter envia e Shift+Enter quebra linha (a preferência "Send with the Enter key", em Settings → General, troca para Ctrl+Enter).

## 2. Chat (tela principal)

1. **Home** (`data-view="home"`): compositor centralizado na vertical (`padding-bottom: 10vh`), saudação serif 32px com a marca, sugestões (`.chips`) abaixo, disclaimer. O histórico é escondido.
2. **Conversa**: coluna de 752px, mensagens com `gap: 14px`, compositor fixo embaixo (`.dock`), botão "ir para o fim" (`.to-bottom`, 36px circular, flutua 48px acima do dock).
3. **Resposta do assistente** = (opcional) timeline de raciocínio → texto `.answer` → fontes (`.sources`) → arquivos (`.files`) → nota/erro → ações. Ver componentes 5.11–5.13.
4. Streaming: a marca pulsa; o título do timeline faz shimmer; o botão enviar vira "parar".

## 3. Página de catálogo (lista) — `Applications`, `Knowledge`

```
.<x>-page (max 1040, padding 28/32/72)
  ├ header: h1 serif 32 (+ ações à direita)
  ├ toolbar: busca preenchida (flex:1) + ação primária (.btn-primary 40px)
  └ sections: título 17/600 → lista de linhas (badge 46 + corpo)
```

- Linhas clicáveis sem caixa; o hover é um retângulo arredondado que "vaza" 12px para os lados.
- Vazio: caixa tracejada (`.<x>-empty`); sem resultado de busca: mesma caixa com mensagem.
- Reaproveite o par de classes `apps-*`/`kb-*` como modelo (são clones intencionais; ver "Dívidas conhecidas").

## 4. Página de detalhe

```
voltar (.apps-back)
hero: badge 64 + (h1 sans 500 28 + resumo --muted) + CTA (.btn-primary 36px)   ← border-bottom
body: grade [ conteúdo 1fr | lateral 240px ] gap 48
   conteúdo: descrição 16/1.6 (68ch) · vitrine (carrossel) · "Details" (fatos) · seções extras
   lateral:  metadados (rótulo 14px --muted + valor) · tags
```

≤ 820px: hero quebra linha, `body` vira uma coluna (gap 28px), fatos viram 1 coluna.
Edição inline (Knowledge): o título vira `input` e aparece o formulário `.kb-form` (coluna de 720px, campos com `gap: 22px`, rótulo 500, erro 14px `--err`, ações à direita com `padding-top: 4px`).

## 5. Página de configurações

`.set-page` (900px) → cabeçalho + grade `180px | 1fr` (gap 40px): navegação lateral sticky (`top: 16px`) e conteúdo em **grupos** (`.set-group`, `margin-bottom: 36px`, título 16/600) com **linhas** (`.set-row`).
Regras:
- Toda opção é uma linha "rótulo + dica à esquerda, controle à direita". Controle largo (textarea, gráfico) usa `.stacked`.
- Mudanças são **aplicadas na hora** (switch, segmented, choices) — sem botão "Save", exceto campos de texto livre (perfil, instruções), que têm botão e contador.
- Ações destrutivas (apagar dados): `.btn-outline-danger` + diálogo de confirmação.
- Uso/consumo: filtros em segmented, tiles 2×N, gráfico de barras, tabela recolhível ("View data").
- ≤ 820px: navegação vira linha rolável; ≤ 560px: linhas empilham.

## 6. Tela de aplicação (workspace)

Padrão de todas as aplicações (`pw` Parser, `iw` Images, `cw` Content). **Copie `apps/images/` como base.**

```
.<p>w  (flex coluna, bg --bg, position:relative, overflow hidden)
  ├ .<p>w-top 56px   [voltar] [badge 32] [nome + "Preview · … simulated in your browser"] ····· [ações]
  └ .<p>w-main (flex)
       ├ .<p>w-chat / .<p>w-stage   área principal (conversa + compositor, ou quadro)
       └ .<p>p-panel  340px  painel de configurações (abas sublinhadas), borda esquerda
```

- **Conversa** (`.<p>c`): coluna centralizada (820–980px, `padding: 24px 24px 12px`, `gap: 24px`), mensagens do usuário à direita (balão com cauda) e respostas da IA em grade `30px | 1fr` com o avatar de marca (`brandAvatar`).
- **Compositor** (`.<p>w-dock`): `max-width 820–920px`, raio 22px, `--raised`, borda `--line-strong`, foco com anel de acento (ver 01 §4.3). Linha de ações: botões-pílula à esquerda, estimativa (`--muted`, tabular) e botão circular de enviar à direita.
- **Painel** (`.<p>p-panel`): abas sublinhadas → seções com `gap: 20px` → campo = rótulo (560) + controle + dica (12.5px `--muted`). Rodapé fixo (`.<p>p-foot`) com ação principal ou "Reset".
- **Painel off-canvas ≤ 900px**: `position:absolute; top:56px; right:0; bottom:0; width:min(340px,100%); translate:100% 0; transition: translate .2s; box-shadow: -8px 0 24px var(--shadow)`; `.is-panel-open` → `translate: 0 0`; botão de abrir (`.<p>w-panel-btn`) aparece na barra de topo.
- **Escopo de CSS**: tudo prefixado (2 letras) e `.<p>w [hidden] { display:none !important }`; foco: `.<p>w :focus-visible { outline: 2px solid var(--link); outline-offset: 2px }` com exceção para campos de texto.
- **Subtítulo honesto**: `Preview · <o que faz> simulated in your browser`. Custos/tempos com "~" ou "estimate".
- **Persistência**: `localStorage` na chave `deep_agents.apps.<id>`; guarde só configuração e sementes; regenere o resto.
- **Fronteira com o backend**: um único `simulate.js` (função assíncrona com `signal`, `onPhase`, `onProgress`); trocar por chamada real depois não altera a UI.

## 7. Estados (todo componente de dados precisa dos quatro)

| Estado | Padrão visual |
|---|---|
| **Vazio** | Caixa tracejada (`1px dashed --line-strong`, raio 12) com texto `--muted` + **uma ação** (botão ou sugestões clicáveis). Em apps: orbe + título + sugestões. |
| **Carregando** | Spinner (curto), esqueleto (estrutura previsível) ou fases + progresso (geração). `aria-busy="true"` no contêiner; conteúdo anterior pode ficar a 60% de opacidade (`.usage-content[aria-busy]`). |
| **Erro** | Caixa `--err-bg` + texto `--err` com ação de repetir; erro de campo em 14px `--err` abaixo do campo; erro pontual em toast. Mensagem diz **o que fez e o que fazer**, sem jargão. |
| **Sucesso** | Discreto: check `--ok` (por 1,5s em copiar), pílula `is-ok`, toast curto. Não use modais de sucesso. |

Estado adicional: **desabilitado** (`opacity: .4` em botões; `.35` em itens de segmented com `cursor: not-allowed`), **bloqueado durante execução** (bloqueie ações que corrompem estado, como "Clear" enquanto gera, em vez de tratar a inconsistência depois).

## 8. Confirmação e desfazer

- Ação irreversível global → `dialog.confirm({ danger: true })` (botão `.btn-danger`).
- Ação local e repetida (limpar conversa, excluir rascunho) → **confirmação em dois cliques** no próprio botão: 1º clique troca o rótulo para "Click again to clear" e marca `data-confirm="1"` (`--err` sobre `--err-bg`), 2º executa; sem 2º clique, um timer devolve o botão ao normal (`CONFIRM_MS` em `apps/images/workspace.js`). Só vale se a ação estiver liberada: durante a geração o clique avisa por toast ("Stop the current image before clearing the chat.").
- Prefira **reversível** (histórico de versões, `undo`) a confirmar.

## 9. Menus, diálogos e foco

- Menu: abre ancorado ao gatilho (abaixo, ou acima se não couber; alinha à direita quando falta espaço), foca o primeiro item, `↑/↓` navegam (circular), `Esc` fecha e **devolve o foco ao gatilho**, `Tab` fecha, clique fora fecha.
- Diálogo nativo (`<dialog>` + `showModal()`): foco preso pelo navegador, `Esc` cancela, foco inicial em "Cancel" (confirmação) ou no campo (prompt).
- Atalhos de teclado são mostrados como `kbd` (11px `--faint`) no item de menu/nav e como `.set-kbd` (mono 12px, borda `--line`) nas configurações.
- Lightbox/carrossel: `←/→` navegam, `Esc` fecha.

## 10. Acessibilidade (regras do projeto)

- **Foco visível sempre**: `:focus-visible { outline: 2px solid var(--link); outline-offset: 1px }` (global). Campos de texto trocam por `border-color: var(--link)`. Em listas dentro de contêiner com `overflow:hidden`, use `outline-offset: -2px`.
- **Semântica**: `role="switch"`, `role="radiogroup"`/`radio` com `aria-checked`, abas com `aria-selected`, navegação com `aria-current="page"`, gatilho de menu com `aria-haspopup` + `aria-expanded`, lista de resultados `role="listbox"` + `aria-selected`, diálogos com `aria-labelledby`, regiões vivas (`#thread` com `aria-live="polite"`, toast `role="status"`).
- **Nomes**: botão só com ícone leva `aria-label` e `title`; ícones decorativos `aria-hidden="true"` (o helper `icon()` já faz).
- **Mouse-only é proibido**: tudo que aparece no hover também aparece no foco (`:focus-within`, `:focus-visible`) e em `hover: none`.
- **Movimento**: respeitar `prefers-reduced-motion` (ver 01 §5.3).
- **Contraste**: ver 01 §1.7; texto essencial nunca em `--faint`.
- **Alvos de toque**: os controles compactos têm 24–28px (abaixo dos 44px recomendados para toque). Em telas de toque (`hover: none`/≤ 820px) mantenha as ações visíveis e, ao criar controle novo, prefira ≥ 32px.
- **Idioma**: `<html lang="en">`; texto em inglês.

## 11. Responsividade (resumo operacional)

1. Desktop-first; reduza com `max-width`.
2. Em 900px painéis laterais viram off-canvas; em 820px a sidebar vira gaveta e as páginas ganham padding menor; em 640/560px grades e linhas empilham.
3. Nada de largura fixa em pixels dentro de conteúdo fluido: use `minmax(0, 1fr)`, `min-width: 0` nos filhos flex e `overflow-wrap: anywhere`.
4. Use `100dvh` (não `100vh`) para alturas de tela.
5. Colunas de leitura têm teto (`--column`, `68ch`), nunca ocupam a tela inteira.

## 12. Tom de voz e conteúdo

- Interface em **inglês**, frases curtas, verbos diretos ("Add files", "Run", "Try again"). Sem ponto final em rótulos e botões; com ponto em frases completas de ajuda.
- Capitalização de frase ("New chat", "Agent details"), não Title Case.
- Estado vazio explica o próximo passo em uma linha e oferece a ação.
- Estimativas e simulações são declaradas ("Preview", "~", "simulated in your browser"). Nunca peça chave de API nem finja rede onde não há.
- Datas e números: tabular, formatação por `js/core/format.js`.
