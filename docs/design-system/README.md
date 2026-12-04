# Design System: Deep Agents

> **Abra [index.html](index.html) no navegador.** É a documentação visual completa (cores, tipografia, componentes vivos, padrões, tema claro/escuro) e usa o CSS real do produto. Os arquivos `.md` abaixo são a versão em texto, útil para busca e revisão em PR.

Referência do design visual e de interação do front-end do Deep Agents. Foi extraída do código existente (não de um Figma): **o CSS é a fonte da verdade** e este documento descreve o que ele faz, para que telas e componentes novos nasçam iguais aos atuais.

> Escopo: `src/frontend/web/chat/` (aplicação principal, "o app"), `src/frontend/tracing/` (painel de rastreamento, "o tracing") e, no fim, a paleta da CLI (`src/frontend/cli/theme.py`).
> Idioma: texto da interface em **inglês**; comentários e docstrings em português; nomes de código em inglês.

## Índice

| Arquivo | O que responde |
|---|---|
| [01-foundations.md](01-foundations.md) | Cores (todos os tokens, claro e escuro), tipografia, espaçamento, raios, bordas, sombras, movimento, z-index, breakpoints, ícones, grid e larguras. |
| [02-components.md](02-components.md) | Catálogo de componentes: anatomia, medidas, estados, classes e markup. Botões, campos, navegação, overlays, cartões, feedback, tabelas, gráficos etc. |
| [03-patterns.md](03-patterns.md) | Como as peças se juntam: shell do app, páginas de catálogo/detalhe, tela de aplicação (workspace), estados vazios/carregando/erro, confirmações, atalhos, responsividade, acessibilidade. |
| [04-tracing.md](04-tracing.md) | O que o painel de rastreamento acrescenta ao sistema: tokens extras, tipos de span, séries de gráfico, componentes próprios. |
| [05-building-new.md](05-building-new.md) | Guia prático para criar algo novo: checklist, receitas copiáveis, convenção de nomes/prefixos, helpers JS, o que **não** fazer, dívidas conhecidas. |

## Princípios (o que dá a "cara" do produto)

1. **Neutro e silencioso.** Superfícies quase sem cor (branco/cinza no claro, `#191919` no escuro). A cor é rara e significa algo.
2. **Um acento só: o laranja da marca** (`--accent #d97757`). Aparece em seleção, foco de compositor, avatar, progresso e detalhes. Cores de apoio (azul/verde/roxo/rosa/ocre) existem para **distinguir categorias**, nunca para decorar.
3. **Hierarquia por peso e cinza, não por caixas.** Texto principal (`--text`), secundário (`--text-2`), apoio (`--muted`), quase invisível (`--faint`). Divisores são linhas de 1px translúcidas (`--line`), não blocos coloridos.
4. **Translúcido em vez de sólido.** Hover, ativo, bordas, sombras e sobras de texto são pretos/brancos com alfa. Por isso o mesmo token funciona em qualquer superfície e nos dois temas.
5. **Serifa para voz, sans para ferramenta.** Títulos de página, saudação, respostas do assistente e texto longo usam **Source Serif 4**; controles, rótulos, tabelas e dados usam **Inter**; código usa a mono do sistema.
6. **Cantos generosos e consistentes.** 8px para controles, 10–12px para listas/painéis, 14–16px para cartões, pílula (`99px`) para chips e etiquetas, círculo para ações primárias de compositor.
7. **Movimento curto e funcional.** 120–220ms, só para revelar, selecionar ou indicar trabalho. Tudo respeita `prefers-reduced-motion`.
8. **Claro/escuro automáticos.** Nenhuma view usa cor literal: tudo passa por variáveis com `light-dark()`.
9. **Honestidade.** Telas simuladas dizem que são prévia ("Preview · … simulated in your browser"); custos e tempos aparecem como estimativa.
10. **Sem build, sem CDN, sem script inline.** JS puro em módulos ES, CSS puro; CSP `script-src 'self'`. O design system é CSS + convenções, não uma biblioteca de componentes.

## Mapa do código

```
src/frontend/web/chat/
  styles/tokens.css        ← tokens (fonte da verdade das cores/fontes/larguras)
  styles/base.css          ← reset, foco, ícones, .icon-btn, .app/.main, .mark, reduced-motion
  styles/*.css             ← sidebar, composer, conversation, overlays (menu/dialog/toast/btn),
                             settings (campos/switch/segmented/tiles/gráfico), files, applications, agents
  knowledge/knowledge.css  ← página "Knowledge" (mesmo padrão de catálogo/detalhe de Applications)
  apps/<id>/<id>.css       ← uma tela por aplicação, com prefixo de 2 letras (parser, images, content)
  apps/<id>/showcase.css   ← arte SVG da vitrine da aplicação
  js/ui/                   ← helpers: dom (el/icon), controls (group/row/toggle/segmented), menu, dialog, toast
  js/core/theme.js         ← preferências de aparência (tema, fonte, tamanho)
  index.html               ← sprite de ícones (<symbol id="i-…">) + esqueleto do shell
src/frontend/tracing/src/css/   ← 00_tokens … 75_data (mesmos tokens + extras do tracing)
```

## Como manter este documento

- Mudou um token em `tokens.css`? Atualize a tabela em `01-foundations.md`.
- Criou um componente que será reutilizado (2+ telas)? Documente em `02-components.md` e, se for repetição de um padrão antigo, considere extrair para CSS compartilhado (ver "Dívidas conhecidas" em `05-building-new.md`).
- Os valores aqui foram lidos do código em 2026-12-04. Em caso de divergência, o código vence; corrija o documento.
