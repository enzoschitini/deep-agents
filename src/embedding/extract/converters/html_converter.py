"""HTML em Markdown: só o conteúdo principal, sem menu, rodapé, cookies, anúncios, chat e scripts.

Como testar, na raiz do repositório:
    uv run python src/embedding/extract/converters/html_converter.py

Confere, na página de teste: título, seções, listas aninhadas, tabelas com mescla, bloco de código com linguagem,
citação, e nada de menu, cookies, chat, propaganda ou texto escondido. Esperado na última linha: "html_converter: ok".
"""

import logging
import re
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[4]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from bs4 import BeautifulSoup, Comment, NavigableString, Tag  # noqa: E402

from src.embedding.extract.common.table import MarkdownTable, SpanCell  # noqa: E402
from src.embedding.extract.common.text import decode_text  # noqa: E402
from src.embedding.extract.errors import guarded  # noqa: E402

logger = logging.getLogger("embedding.extract.html")

NOISE_TAGS = ("script", "style", "noscript", "template", "iframe", "form", "button", "input", "select", "textarea",
              "object", "embed", "canvas")
NOISE_ROLES = {"navigation", "banner", "contentinfo", "complementary", "search", "dialog", "alertdialog"}
NOISE_TERMS = {"cookie", "cookies", "consent", "newsletter", "advert", "ad", "ads", "promo", "chat", "share",
               "social", "breadcrumb", "feedback"}
HIDDEN_STYLE = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden", re.IGNORECASE)
TOKEN_SPLIT = re.compile(r"[\s\-_]+")
HEADINGS = {f"h{level}": level for level in range(1, 7)}
CONTAINERS = {"div", "section", "article", "main", "body", "header", "footer", "span", "center", "html"}
BLOCK_TAGS = set(HEADINGS) | CONTAINERS | {"p", "ul", "ol", "table", "pre", "blockquote", "hr", "figure",
                                            "figcaption", "details", "summary", "dl", "dt", "dd", "address"}
SPACES = re.compile(r"\s+")


class HtmlConverter:
    """Converte HTML em Markdown percorrendo o conteúdo principal elemento por elemento."""

    @guarded()
    def convert(self, data: bytes) -> str:
        """Markdown da página data; o <title> vira # quando a página não tem <h1>."""
        soup = BeautifulSoup(decode_text(data), "html.parser")
        title = soup.title.get_text(" ", strip=True) if soup.title else ""
        self._drop_noise(soup)
        root = self._main_root(soup)
        blocks = self._render_blocks(root)
        if title and not any(block.startswith("# ") for block in blocks):
            blocks.insert(0, f"# {title}")
        return "\n\n".join(blocks)

    @guarded()
    def _drop_noise(self, soup: BeautifulSoup) -> None:
        """Remove de soup scripts, elementos escondidos, navegação e blocos de cookies, anúncios e afins."""
        for comment in soup.find_all(string=lambda text: isinstance(text, Comment)):
            comment.extract()
        if soup.head:
            soup.head.decompose()
        for svg in soup.find_all("svg"):
            label = svg.find("title")
            text = label.get_text(" ", strip=True) if label else svg.get("aria-label", "")
            svg.replace_with(soup.new_string(f"[Imagem: {text}]" if text else ""))
        for tag in soup.find_all(NOISE_TAGS):
            tag.decompose()
        for tag in soup.find_all(["nav", "aside"]):
            tag.decompose()
        for tag in soup.find_all(["header", "footer"]):
            if not tag.find_parent(["main", "article"]):
                tag.decompose()
        for tag in list(soup.find_all(True)):
            if tag.decomposed or tag.parent is None:
                continue
            if self._is_noise(tag):
                tag.decompose()

    @staticmethod
    def _is_noise(tag: Tag) -> bool:
        """Se tag está escondido, tem papel de navegação ou uma classe/id de ruído."""
        attrs = tag.attrs or {}
        if "hidden" in attrs or str(attrs.get("aria-hidden", "")).lower() == "true":
            return True
        if HIDDEN_STYLE.search(str(attrs.get("style", ""))):
            return True
        if str(attrs.get("role", "")).lower() in NOISE_ROLES:
            return True
        classes = attrs.get("class", [])
        names = " ".join(classes if isinstance(classes, list) else [str(classes)]) + " " + str(attrs.get("id", ""))
        return any(token in NOISE_TERMS for token in TOKEN_SPLIT.split(names.lower()) if token)

    @staticmethod
    def _main_root(soup: BeautifulSoup) -> Tag:
        """Raiz do conteúdo: <main>, senão <article>, senão [role=main], senão o <body> (ou o documento)."""
        return (soup.find("main") or soup.find("article") or soup.find(attrs={"role": "main"})
                or soup.body or soup)

    def _render_blocks(self, node: Tag, depth: int = 0) -> list[str]:
        """Blocos Markdown dos filhos de node; depth: nível de aninhamento das listas."""
        blocks: list[str] = []
        inline: list[str] = []

        def flush() -> None:
            """Fecha o parágrafo formado pelo texto solto acumulado."""
            text = SPACES.sub(" ", "".join(inline)).strip()
            if text:
                blocks.append(text)
            inline.clear()

        for child in node.children:
            if isinstance(child, NavigableString):
                inline.append(str(child))
                continue
            if not isinstance(child, Tag):
                continue
            name = child.name
            if name not in BLOCK_TAGS and name not in ("li",):
                inline.append(self._render_inline(child))
                continue
            flush()
            if name in HEADINGS:
                text = SPACES.sub(" ", self._render_inline(child)).strip()
                if text:
                    blocks.append(f"{'#' * HEADINGS[name]} {text}")
            elif name in ("p", "dt", "dd", "address", "figcaption", "summary"):
                text = SPACES.sub(" ", self._render_inline(child)).strip()
                if text:
                    blocks.append(f"**{text}**" if name in ("dt", "summary") else
                                  f"*{text}*" if name == "figcaption" else text)
            elif name in ("ul", "ol"):
                text = self._render_list(child, depth)
                if text:
                    blocks.append(text)
            elif name == "table":
                text = self._render_table(child)
                if text:
                    blocks.append(text)
            elif name == "pre":
                blocks.append(self._render_code(child))
            elif name == "blockquote":
                inner = self._render_blocks(child, depth)
                if inner:
                    blocks.append("\n".join(f"> {line}".rstrip() for line in "\n\n".join(inner).splitlines()))
            elif name == "hr":
                blocks.append("---")
            else:
                blocks.extend(self._render_blocks(child, depth))
        flush()
        return blocks

    def _render_list(self, node: Tag, depth: int) -> str:
        """Lista Markdown de node (ul/ol), com sublistas indentadas na coluna do texto do item."""
        lines = []
        ordered = node.name == "ol"
        start = int(node.get("start", 1)) if str(node.get("start", "1")).isdigit() else 1
        for offset, item in enumerate(node.find_all("li", recursive=False)):
            marker = f"{start + offset}." if ordered else "-"
            parts = self._render_blocks(item, depth + 1)
            if not parts:
                continue
            pad = " " * (len(marker) + 1)
            body = "\n".join(parts).splitlines()
            lines.append(f"{marker} {body[0]}")
            lines.extend(f"{pad}{line}" if line else "" for line in body[1:])
        return "\n".join(lines)

    @staticmethod
    def _render_code(node: Tag) -> str:
        """Bloco de código cercado, com a linguagem da classe language-x quando houver."""
        code = node.find("code") or node
        language = next((name[len("language-"):] for name in code.get("class", []) or []
                         if name.startswith("language-")), "")
        text = code.get_text().strip("\n")
        fence = "````" if "```" in text else "```"
        return f"{fence}{language}\n{text}\n{fence}"

    def _render_inline(self, node: Tag | NavigableString) -> str:
        """Texto de node com negrito, itálico, código, links e imagens."""
        if isinstance(node, NavigableString):
            return str(node)
        name = node.name
        if name == "br":
            return " "
        if name == "img":
            alt = node.get("alt", "").strip()
            return f"[Imagem: {alt}]" if alt else ""
        inner = "".join(self._render_inline(child) for child in node.children if isinstance(child, (Tag, NavigableString)))
        text = SPACES.sub(" ", inner)
        core = text.strip()
        if not core:
            return text
        lead = " " if text[:1].isspace() else ""
        tail = " " if text[-1:].isspace() else ""
        if name in ("strong", "b"):
            return f"{lead}**{core}**{tail}"
        if name in ("em", "i", "cite"):
            return f"{lead}*{core}*{tail}"
        if name in ("code", "kbd", "samp"):
            return f"{lead}`{core}`{tail}"
        if name == "a":
            href = node.get("href", "").strip()
            if href and not href.startswith(("#", "javascript:")):
                return f"{lead}[{core}]({href}){tail}"
        return text

    @guarded()
    def _render_table(self, table: Tag) -> str:
        """Tabela Markdown de table: linhas do thead como cabeçalho, mescla aberta, legenda e tfoot."""
        caption = table.find("caption")
        caption_text = SPACES.sub(" ", self._render_inline(caption)).strip() if caption else ""
        sections = {"thead": [], "tbody": [], "tfoot": []}
        for row in table.find_all("tr"):
            if row.find_parent("table") is not table:
                continue
            parent = row.parent.name if row.parent and row.parent.name in sections else "tbody"
            cells = [SpanCell(SPACES.sub(" ", self._render_inline(cell)).strip(),
                              colspan=self._span(cell, "colspan"), rowspan=self._span(cell, "rowspan"))
                     for cell in row.find_all(["th", "td"], recursive=False)]
            if cells:
                sections[parent].append(cells)
        header_rows = len(sections["thead"])
        rows = sections["thead"] + sections["tbody"] + sections["tfoot"]
        if not rows:
            return ""
        text = MarkdownTable.from_spanned(rows, header_rows=max(header_rows, 1)).render()
        return f"**{caption_text}**\n\n{text}" if caption_text else text

    @staticmethod
    def _span(cell: Tag, attribute: str) -> int:
        """Valor de colspan/rowspan da célula (1 se ausente ou inválido)."""
        value = str(cell.get(attribute, "1")).strip()
        return max(int(value), 1) if value.isdigit() else 1


if __name__ == "__main__":
    logging.basicConfig(level=logging.CRITICAL)
    sample = _ROOT / "src/embedding/files_from_test/central_ajuda_rastreamento.html"
    markdown = HtmlConverter().convert(sample.read_bytes())
    assert markdown.startswith("# Como funciona o rastreamento de cargas"), markdown[:200]
    assert "## Visão geral" in markdown and "### Status que exigem ação sua" in markdown
    assert "1. **Leituras de código de barras**" in markdown
    assert "\n   1. atualizada a cada 5" in markdown, "sublista"
    assert "| Região | Filial | UF | Prazo" in markdown, "tabela com mescla"
    assert "```bash\ncurl" in markdown and "```json" in markdown
    assert "> “Recebi o aviso" in markdown
    assert "[Imagem: Percentual de entregas no prazo" in markdown
    for noise in ("Rastrear encomenda", "Aceitar todos", "Marina", "FRETE2023", "texto-de-teste-ab",
                  "Publicidade", "Neste artigo", "Receba novidades", "Quem somos", "INITIAL_STATE",
                  "Este artigo foi útil", "Central de ajuda", "Busque por"):
        assert noise not in markdown, noise
    print("html_converter: ok")
