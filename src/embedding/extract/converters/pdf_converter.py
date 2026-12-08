"""PDF em Markdown com o pymupdf4llm (modo layout): títulos, colunas, listas e tabelas.

Como testar, na raiz do repositório (~20 s, lê o PDF de teste):
    uv run python src/embedding/extract/converters/pdf_converter.py

Confere: títulos e tabelas presentes, sem marca d'água, aviso da página escaneada, campos do formulário,
marcador de página e PDF inválido recusado como ConversionError. Esperado na última linha: "pdf_converter: ok".
"""

import logging
import re
import sys
from collections import Counter
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[4]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import pymupdf  # noqa: E402
import pymupdf4llm  # noqa: E402

from src.embedding.extract.common.table import MarkdownTable  # noqa: E402
from src.embedding.extract.errors import ConversionError, guarded  # noqa: E402

logger = logging.getLogger("embedding.extract.pdf")

HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
LEADER_DOTS = re.compile(r"(?:\.\s*){4,}(?:<br>)?")
CHECKBOX_VALUES = {"off": "não", "no": "não", "": "não", "on": "sim", "yes": "sim"}
EMPHASIS = re.compile(r"(\*\*|__|(?<!\w)_|_(?!\w))")
SCANNED_NOTE = "> [Página {page}: imagem sem texto extraível — precisa de OCR]"
WIDGET_TYPES = {
    pymupdf.PDF_WIDGET_TYPE_TEXT: "texto",
    pymupdf.PDF_WIDGET_TYPE_CHECKBOX: "caixa de seleção",
    pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON: "opção",
    pymupdf.PDF_WIDGET_TYPE_COMBOBOX: "lista",
    pymupdf.PDF_WIDGET_TYPE_LISTBOX: "lista",
}


class PdfConverter:
    """Converte PDF em Markdown, uma página por vez, marcando o número de cada página."""

    @guarded()
    def convert(self, data: bytes) -> str:
        """Markdown do PDF data, com aviso nas páginas só de imagem e os campos de formulário no fim."""
        with pymupdf.open(stream=data, filetype="pdf") as document:
            if document.needs_pass:
                raise ConversionError("PDF protegido por senha")
            watermarks = self._watermark_texts(document)
            parts = []
            for index, chunk in enumerate(self._render_pages(document)):
                number = chunk.get("metadata", {}).get("page_number", index + 1)
                text = self._clean_page(chunk.get("text", ""), watermarks)
                if not text.strip() and document[number - 1].get_images():
                    text = SCANNED_NOTE.format(page=number)
                parts.append(f"<!-- página {number} -->\n\n{text.strip()}")
            fields = self._form_fields(document)
        if fields:
            parts.append(fields)
        return "\n\n".join(parts)

    @guarded()
    def _render_pages(self, document: pymupdf.Document) -> list[dict]:
        """Páginas de document em Markdown, sem cabeçalho e rodapé repetidos e sem OCR."""
        return pymupdf4llm.to_markdown(document, page_chunks=True, header=False, footer=False,
                                       use_ocr=False, show_progress=False)

    def _watermark_texts(self, document: pymupdf.Document) -> set[str]:
        """Textos inclinados que aparecem em pelo menos metade das páginas (marca d'água); vazio se falhar."""
        try:
            pages: Counter[str] = Counter()
            for page in document:
                found = set()
                for block in page.get_text("dict").get("blocks", []):
                    for line in block.get("lines", []):
                        text = "".join(span["text"] for span in line.get("spans", [])).strip()
                        if text and abs(line.get("dir", (1, 0))[1]) > 0.1:
                            found.add(text)
                pages.update(found)
            limit = max(2, len(document) / 2)
            return {text for text, count in pages.items() if count >= limit}
        except Exception as error:
            logger.warning("marca d'água não detectada (%s: %s)", type(error).__name__, error)
            return set()

    @staticmethod
    def _clean_page(text: str, watermarks: set[str]) -> str:
        """text sem marca d'água e sem pontilhado de sumário, com títulos sem ênfase; títulos vazios saem."""
        lines = []
        for line in text.splitlines():
            stripped = line.strip().strip("*_ ")
            if stripped in watermarks:
                continue
            for mark in watermarks:
                line = line.replace(f"{mark}<br>", "").replace(f"<br>{mark}", "")
            line = LEADER_DOTS.sub(" ", line)
            heading = HEADING.match(line)
            if heading:
                title = EMPHASIS.sub("", heading.group(2)).strip()
                if not title or title in watermarks:
                    continue
                line = f"{heading.group(1)} {title}"
            lines.append(line)
        return "\n".join(lines)

    def _form_fields(self, document: pymupdf.Document) -> str:
        """Seção com os campos de formulário (página, nome, tipo, valor); vazio se não houver ou falhar."""
        try:
            rows = [["Página", "Campo", "Tipo", "Valor"]]
            for page in document:
                for widget in page.widgets() or []:
                    kind = WIDGET_TYPES.get(widget.field_type, widget.field_type_string.lower())
                    value = widget.field_value
                    if isinstance(value, bool):
                        value = "sim" if value else "não"
                    elif widget.field_type == pymupdf.PDF_WIDGET_TYPE_CHECKBOX:
                        value = CHECKBOX_VALUES.get(str(value).lower(), str(value))
                    rows.append([str(page.number + 1), widget.field_name or "", kind, str(value or "")])
            if len(rows) == 1:
                return ""
            return "## Campos do formulário\n\n" + MarkdownTable(rows).render()
        except Exception as error:
            logger.warning("campos de formulário não lidos (%s: %s)", type(error).__name__, error)
            return ""


if __name__ == "__main__":
    logging.basicConfig(level=logging.CRITICAL)
    sample = _ROOT / "src/embedding/files_from_test/relatorio_anual_2025.pdf"
    markdown = PdfConverter().convert(sample.read_bytes())
    headings = [line for line in markdown.splitlines() if HEADING.match(line)]
    assert len(headings) >= 10, headings
    assert any(line.startswith(("|---", "| ---")) or set(line) <= set("|-: ")
               for line in markdown.splitlines() if line.startswith("|")), "sem tabela"
    assert "<!-- página 17 -->" in markdown
    assert "precisa de OCR" in markdown
    assert "## Campos do formulário" in markdown and "nome_completo" in markdown
    assert "**" not in "".join(headings), headings
    assert not any(line.strip() == "CONFIDENCIAL" for line in markdown.splitlines())
    assert ".  .  ." not in markdown, "pontilhado do sumário"
    assert "| 17 | aceite | caixa de seleção | não |" in markdown
    try:
        PdfConverter().convert(b"isto nao e um pdf")
    except ConversionError:
        pass
    else:
        raise AssertionError("PDF inválido deveria virar ConversionError")
    print("pdf_converter: ok")
