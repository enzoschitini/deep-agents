"""PPTX em Markdown: uma seção por slide, com o título do slide, tópicos por nível, tabelas e notas.

Como testar, na raiz do repositório (monta uma apresentação em memória):
    uv run python src/embedding/extract/converters/pptx_converter.py

Confere: título do slide, tópicos aninhados, tabela e notas do apresentador. Esperado: "pptx_converter: ok".
"""

import logging
import sys
from io import BytesIO
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[4]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from pptx import Presentation  # noqa: E402
from pptx.shapes.group import GroupShape  # noqa: E402

from src.embedding.extract.common.table import MarkdownTable  # noqa: E402
from src.embedding.extract.errors import guarded  # noqa: E402

logger = logging.getLogger("embedding.extract.pptx")


class PptxConverter:
    """Converte PPTX em Markdown, slide por slide."""

    @guarded()
    def convert(self, data: bytes) -> str:
        """Markdown da apresentação data: "## Slide n — título" seguido do conteúdo."""
        presentation = Presentation(BytesIO(data))
        sections = []
        for number, slide in enumerate(presentation.slides, start=1):
            title_shape = slide.shapes.title
            title = " ".join(title_shape.text_frame.text.split()) if title_shape is not None else ""
            blocks = []
            for shape in slide.shapes:
                if title_shape is not None and shape.shape_id == title_shape.shape_id:
                    continue
                blocks.extend(self._shape_blocks(shape))
            if slide.has_notes_slide:
                notes = slide.notes_slide.notes_text_frame.text.strip() if slide.notes_slide.notes_text_frame else ""
                if notes:
                    blocks.append("> **Notas:** " + " ".join(notes.split()))
            heading = f"## Slide {number} — {title}" if title else f"## Slide {number}"
            sections.append("\n\n".join([heading, *blocks]))
        return "\n\n".join(sections)

    def _shape_blocks(self, shape) -> list[str]:
        """Blocos de uma forma: tópicos do texto, tabela, ou o conteúdo das formas agrupadas."""
        if isinstance(shape, GroupShape):
            return [block for inner in shape.shapes for block in self._shape_blocks(inner)]
        if getattr(shape, "has_table", False) and shape.has_table:
            rows = [[cell.text for cell in row.cells] for row in shape.table.rows]
            return [MarkdownTable(rows).render()] if rows else []
        if not getattr(shape, "has_text_frame", False) or not shape.has_text_frame:
            return []
        paragraphs = [(paragraph.level, " ".join(paragraph.text.split()))
                      for paragraph in shape.text_frame.paragraphs if paragraph.text.strip()]
        if not paragraphs:
            return []
        if len(paragraphs) == 1 and paragraphs[0][0] == 0:
            return [paragraphs[0][1]]
        return ["\n".join(f"{'  ' * level}- {text}" for level, text in paragraphs)]


if __name__ == "__main__":
    from pptx.util import Inches

    logging.basicConfig(level=logging.CRITICAL)
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[1])
    slide.shapes.title.text = "Resultados 2025"
    body = slide.placeholders[1].text_frame
    body.text = "Receita cresceu"
    detail = body.add_paragraph()
    detail.text = "14,7% no ano"
    detail.level = 1
    slide.notes_slide.notes_text_frame.text = "Falar do diesel."
    table = deck.slides.add_slide(deck.slide_layouts[5])
    table.shapes.title.text = "Filiais"
    grid = table.shapes.add_table(2, 2, Inches(1), Inches(2), Inches(4), Inches(1)).table
    for (row, column), text in {(0, 0): "Filial", (0, 1): "OTIF", (1, 0): "Recife", (1, 1): "96,5"}.items():
        grid.cell(row, column).text = text
    buffer = BytesIO()
    deck.save(buffer)
    markdown = PptxConverter().convert(buffer.getvalue())
    assert "## Slide 1 — Resultados 2025" in markdown, markdown
    assert "- Receita cresceu\n  - 14,7% no ano" in markdown, markdown
    assert "> **Notas:** Falar do diesel." in markdown, markdown
    assert "## Slide 2 — Filiais" in markdown and "| Recife | 96,5 |" in markdown, markdown
    print("pptx_converter: ok")
