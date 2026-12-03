---
name: simulated-app
description: Cria uma nova aplicação fictícia (front-end simulado, sem backend) no catálogo de Applications do projeto, ao lado de "Parser" e "Image Studio". Use quando o usuário pedir "crie uma aplicação de X", "nova aplicação simulada", "adicionar app de X só com o front" ou descrever o escopo de uma aplicação nova, mesmo sem dizer "simulado". Entrega a tela funcional, a vitrine, o ícone e o registro no catálogo, pronta para integrar com um backend depois.
---

# Aplicação simulada (só front, backend depois)

O usuário descreve **o que a aplicação faz e um pouco do escopo**; você devolve a aplicação pronta e funcionando no navegador, toda simulada. Ele NÃO precisa repetir que é simulada, que o backend vem depois, nem o padrão: isso já está aqui.

Referências vivas do padrão (leia a mais parecida antes de escrever):
- `src/frontend/web/chat/apps/images/` (Image Studio: chat + painel de configurações à direita; a mais completa).
- `src/frontend/web/chat/apps/parser/` (Parser: tela de trabalho com quadro, entrada e saída).
- `src/frontend/web/chat/knowledge/` (precedente de front de mentira com `localStorage`).

## 1. Escopo: pergunte pouco

Parta do que o usuário disse e **decida o resto com bom senso**. Só pergunte (uma vez, no máximo 2-3 perguntas curtas) se faltar algo que muda a forma da tela, por exemplo "chat, formulário com resultado ou quadro?". Se ele pediu "a melhor versão possível", não pergunte nada: assuma, faça e liste as suposições no relatório final.

Defina mentalmente, sem burocracia:
- `id` (minúsculo, sem espaços, ex.: `images`), nome, resumo de uma linha.
- **Forma da tela**: chat com resultados que vão aparecendo / entrada → resultado / quadro editável / lista + detalhe.
- **Controles**: o que vai num painel de configurações (quase sempre vale ter um).
- **O que a simulação produz** (texto, imagens, dados, tabelas) e como é determinística.

## 2. Arquivos

Pasta `src/frontend/web/chat/apps/<id>/`:

| Arquivo | Conteúdo |
|---|---|
| `workspace.js` | `export default class` com construtor `{ id, name, service, onBack, menuButton, notify }`, `mount(parent)` e `destroy()`. Monta barra de topo (menu, voltar, badge com `appIcon`, título, subtítulo "Preview · … simulated in your browser"), a área principal e o painel. |
| `<id>.css` | Estilos da tela, com prefixo próprio (2 letras, ex.: `iw`). Responsivo (painel lateral vira off-canvas abaixo de ~900px), `prefers-reduced-motion`, e `.<prefixo> [hidden]{display:none!important}`. |
| `state.js` | Opções/constantes, `defaults()` e um store com `restore()`/`save()` em `localStorage` na chave `deep_agents.apps.<id>`. **Guarde só configuração e sementes**; regenere o resto. Tire do JSON o que é transitório (ex.: flag `fresh`) com um replacer. |
| `simulate.js` | **A única fronteira com o "backend" futuro.** Uma função assíncrona (`simulateX(entrada, { signal, onPhase, onProgress })`) que resolve com o resultado e rejeita com `AbortError` ao abortar. Tempo e fases fingidos, saída determinística (RNG com semente). |
| `panel.js` (e outros módulos) | Painel de configurações (abas se passar de ~6 controles), lista/resultados, lightbox etc. Um módulo por responsabilidade. |
| `showcase.js` + `showcase.css` | `export const slides = [{ title, text, art() }]` (carrossel; `art` devolve um SVG que segue o tema) e `export const sections = [{ title, build() }]` (blocos depois de "Details"; inclua um "Good to know" que diga claramente que é uma prévia simulada). |

## 3. Registro (4 pontos, sempre)

1. `src/frontend/web/chat/apps/registry.js`: uma linha em `WORKSPACES` e outra em `SHOWCASES` (script `import()` + `new URL("./<id>/<arquivo>.css", import.meta.url).href`).
2. `src/applications/catalog.py`: entrada em `APPLICATIONS` (`name`, `summary` de uma linha, `description` de 2 parágrafos separados por `\n\n`; cuidado: dentro da string Python use `\n\n` literal, não quebras reais). Deixe um comentário: "Front-end only for now: no runner in `server/applications.py` yet." **Não** crie runner nem mexa em `RUNNERS`.
3. `src/frontend/web/chat/js/views/app_icon.js`: glifo SVG próprio em `GLYPHS`/equivalente e, se quiser cor fixa, `COLORS` (`parser: 0, images: 3`; escolha um índice livre).
4. `src/frontend/web/chat/index.html`: só se precisar de símbolos `<symbol id="i-…">` novos (já existem `i-wand`, `i-sliders`, `i-shuffle`, `i-sparkle`, `i-stop`, `i-chevron`; reutilize antes de criar).

## 4. Regras de ouro

- JavaScript puro em módulos ES, **sem build, sem CDN, sem script inline** (a CSP é `script-src 'self'`). Sem dependências novas.
- Helpers existentes: `el`/`icon` (`js/ui/dom.js`), `segmented`/`toggle` (`js/ui/controls.js`), `Menu`; classes globais `.btn`, `.icon-btn`, `.set-input`, `.set-select`, `.set-textarea`, `.segmented`. Cores só por variáveis de `styles/tokens.css` (claro/escuro automático).
- **Idiomas**: texto da interface em inglês; comentários e docstrings em português; nomes de código em inglês.
- **Honestidade na UI**: subtítulo "Preview · … simulated in your browser" e custos/tempos mostrados como estimativa. Nada que finja ser real (nada de pedir chave de API, nada de rede).
- Nada sai do navegador. Não chame `service`/API para a aplicação.
- Qualidade percebida conta: estado vazio com sugestões clicáveis, estados de carregando (fases, progresso), parar (Stop/Esc), erro amigável, desfazer/limpar com confirmação em dois cliques, atalhos de teclado, foco visível, `aria-label`s, responsivo.
- Bloqueie ações que corrompem estado durante a execução (ex.: limpar enquanto gera) em vez de tratar o estado inconsistente depois.
- Edições pequenas e no padrão existente; não refatore as outras aplicações.
- **Sem testes**, a menos que o usuário peça. Não faça commit sem pedido.
- Para escrever arquivos grandes use a ferramenta Write (heredoc de shell quebra com aspas e `${}`).

## 5. Verificação (faça antes de dizer "pronto")

```bash
for f in src/frontend/web/chat/apps/<id>/*.js; do node --check "$f"; done
uv run python src/applications/catalog.py          # esperado: catalog: ok
```
Se `uv` não estiver à mão: `python src/applications/catalog.py`. Se o gerador tiver lógica pura (`art.js`, `simulate.js`), rode um smoke com `node` sobre várias entradas procurando `NaN`/`undefined`.

Tente abrir de verdade: `python -m src.frontend.web.server --port 5000` e `#applications` → a aplicação → Run. Se não puder abrir um navegador, **diga que não viu a interface rodando**; não afirme que ficou bonito/funcionando sem ter visto.

## 6. Relatório final (curto, em português)

Comece com uma linha "Escrito para: o desenvolvedor do projeto". Depois: o que o usuário vê, onde estão os arquivos, como abrir (`python -m src.frontend.web.server --port 5000`, `#applications`, escolher a aplicação, Run), o que foi verificado e o que não foi, as suposições que você fez no escopo e o ponto de troca para o backend real (`simulate.js`; falta o runner em `server/applications.py`).
