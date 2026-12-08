"""DOCX em Markdown: títulos, listas, negrito/itálico, links, tabelas mescladas e comentários de revisão.

Revisões entram na versão final (inserções sim, exclusões não); texto oculto e o sumário automático ficam de fora.

Como testar, na raiz do repositório:
    uv run python src/embedding/extract/converters/docx_converter.py

Confere, no contrato de teste: títulos, listas, link, tabela, inserção presente, exclusão e nota oculta ausentes,
comentário no fim; e um DOCX inválido recusado como ConversionError. Esperado na última linha: "docx_converter: ok".
"""

import dataclasses
import logging
import re
import sys
from io import BytesIO
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[4]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from docx import Document  # noqa: E402
from docx.document import Document as DocxDocument  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.table import Table, _Cell  # noqa: E402
from docx.text.paragraph import Paragraph  # noqa: E402

from src.embedding.extract.common.table import MarkdownTable, SpanCell  # noqa: E402
from src.embedding.extract.errors import guarded  # noqa: E402

logger = logging.getLogger("embedding.extract.docx")

HEADING_STYLE = re.compile(r"^(?:heading|título|titulo)\s*(\d)$", re.IGNORECASE)
LIST_STYLE = re.compile(r"^list\s+(bullet|number)(?:\s+(\d))?$", re.IGNORECASE)
TOC_STYLE = re.compile(r"^(?:toc|sumário|sumario)\s*\d*$", re.IGNORECASE)
CONTAINERS = {qn(tag) for tag in ("w:ins", "w:smartTag", "w:sdt", "w:sdtContent", "w:customXml", "w:fldSimple",
                                  "w:moveTo")}
FALSE_VALUES = {"0", "false", "off"}


@dataclasses.dataclass
class _Segment:
    """Trecho de texto com a mesma formatação."""

    text: str
    bold: bool = False
    italic: bool = False


class DocxConverter:
    """Converte DOCX em Markdown percorrendo parágrafos e tabelas na ordem do documento."""

    def __init__(self) -> None:
        """Começa sem campo de sumário aberto e sem numeração carregada."""
        self._fields: list[str] = []
        self._numbering = None
        self._document: DocxDocument | None = None

    @guarded()
    def convert(self, data: bytes) -> str:
        """Markdown do DOCX data, com os comentários de revisão no fim."""
        document = Document(BytesIO(data))
        self._document = document
        self._fields = []
        self._numbering = self._numbering_part(document)
        blocks: list[str] = []
        previous_list = False
        for item in document.iter_inner_content():
            if isinstance(item, Table):
                block, is_list = self._table(item), False
            else:
                block = self._paragraph(item)
                is_list = bool(block) and block.lstrip().startswith(("- ", "1. "))
            if not block:
                continue
            if is_list and previous_list:
                blocks[-1] += "\n" + block
            else:
                blocks.append(block)
            previous_list = is_list
        comments = self._comments(document)
        if comments:
            blocks.append(comments)
        return "\n\n".join(blocks)

    @guarded()
    def _paragraph(self, paragraph: Paragraph) -> str:
        """Linha Markdown de paragraph: título, item de lista ou parágrafo; vazio para sumário e parágrafo vazio."""
        style = paragraph.style.name if paragraph.style is not None else ""
        if TOC_STYLE.match(style):
            self._inline(paragraph)
            return ""
        if style.lower() == "title":
            text = self._inline(paragraph, plain=True)
            return f"# {text}" if text else ""
        heading = HEADING_STYLE.match(style)
        if heading:
            text = self._inline(paragraph, plain=True)
            return f"{'#' * min(int(heading.group(1)), 6)} {text}" if text else ""
        text = self._inline(paragraph)
        if not text:
            return ""
        marker = self._list_marker(paragraph)
        if marker:
            symbol, level = marker
            return f"{'  ' * level}{symbol} {text}"
        return text

    def _inline(self, paragraph: Paragraph, plain: bool = False) -> str:
        """Texto de paragraph com negrito, itálico, links e imagens; plain: sem ênfase (para títulos)."""
        return self._render(self._walk(paragraph._p, paragraph), plain).strip()

    def _walk(self, element, paragraph: Paragraph) -> list[_Segment | tuple[str, list]]:
        """Trechos do elemento, na ordem: runs visíveis, inserções e links; exclusões ficam de fora."""
        parts: list[_Segment | tuple[str, list]] = []
        for child in element:
            if child.tag == qn("w:r"):
                parts.extend(self._run(child))
            elif child.tag in CONTAINERS:
                parts.extend(self._walk(child, paragraph))
            elif child.tag == qn("w:hyperlink"):
                inner = self._walk(child, paragraph)
                url = self._hyperlink_url(child, paragraph)
                parts.append((url, inner) if url else ("", inner))
        return parts

    def _run(self, run) -> list[_Segment]:
        """Trechos de um w:r: ignora texto oculto e o resultado do campo de sumário."""
        properties = run.find(qn("w:rPr"))
        hidden = properties is not None and self._flag(properties, "w:vanish")
        bold = properties is not None and self._flag(properties, "w:b")
        italic = properties is not None and self._flag(properties, "w:i")
        pieces = []
        for child in run:
            if child.tag == qn("w:fldChar"):
                kind = child.get(qn("w:fldCharType"))
                if kind == "begin":
                    self._fields.append("")
                elif kind == "end" and self._fields:
                    self._fields.pop()
            elif child.tag == qn("w:instrText") and self._fields:
                self._fields[-1] += child.text or ""
            elif hidden or any(field.strip().upper().startswith("TOC") for field in self._fields):
                continue
            elif child.tag == qn("w:t"):
                pieces.append(_Segment(child.text or "", bold, italic))
            elif child.tag in (qn("w:tab"), qn("w:br"), qn("w:cr")):
                if child.get(qn("w:type")) != "page":
                    pieces.append(_Segment(" ", bold, italic))
            elif child.tag == qn("w:drawing"):
                pieces.append(_Segment(self._image_label(child)))
        return pieces

    @staticmethod
    def _flag(properties, tag: str) -> bool:
        """Se a propriedade booleana tag está ligada em properties."""
        node = properties.find(qn(tag))
        return node is not None and (node.get(qn("w:val")) or "true").lower() not in FALSE_VALUES

    @staticmethod
    def _image_label(drawing) -> str:
        """Marcador da imagem com a descrição dela, se houver."""
        for node in drawing.iter():
            if node.tag.endswith("}docPr"):
                text = (node.get("descr") or node.get("title") or "").strip()
                return f"[Imagem: {text}]" if text else "[Imagem]"
        return "[Imagem]"

    @staticmethod
    def _hyperlink_url(link, paragraph: Paragraph) -> str:
        """Endereço do link (externo pelo r:id ou âncora interna)."""
        relation = link.get(qn("r:id"))
        if relation and relation in paragraph.part.rels:
            return paragraph.part.rels[relation].target_ref
        anchor = link.get(qn("w:anchor"))
        return f"#{anchor}" if anchor else ""

    def _render(self, parts: list[_Segment | tuple[str, list]], plain: bool) -> str:
        """Junta trechos vizinhos de mesma formatação e aplica ** e *."""
        output = []
        merged: list[_Segment] = []

        def flush() -> None:
            """Escreve os trechos acumulados; ênfase no meio de uma palavra é descartada."""
            for index, segment in enumerate(merged):
                before = merged[index - 1].text[-1:] if index else ""
                after = merged[index + 1].text[:1] if index + 1 < len(merged) else ""
                inside_word = ((before.isalnum() and segment.text[:1].isalnum())
                               or (after.isalnum() and segment.text[-1:].isalnum()))
                output.append(self._emphasis(segment, plain or inside_word))
            merged.clear()

        for part in parts:
            if isinstance(part, tuple):
                flush()
                url, inner = part
                text = self._render(inner, plain).strip()
                output.append(f"[{text}]({url})" if url and text else text)
                continue
            if merged and (merged[-1].bold, merged[-1].italic) == (part.bold, part.italic):
                merged[-1].text += part.text
            else:
                merged.append(dataclasses.replace(part))
        flush()
        return "".join(output)

    @staticmethod
    def _emphasis(segment: _Segment, plain: bool) -> str:
        """Texto do trecho com a marca de ênfase, deixando os espaços das pontas fora dela."""
        core = segment.text.strip()
        if plain or not core or not (segment.bold or segment.italic):
            return segment.text
        mark = "***" if segment.bold and segment.italic else "**" if segment.bold else "*"
        lead = segment.text[:len(segment.text) - len(segment.text.lstrip())]
        tail = segment.text[len(segment.text.rstrip()):]
        return f"{lead}{mark}{core}{mark}{tail}"

    def _list_marker(self, paragraph: Paragraph) -> tuple[str, int] | None:
        """Marcador ("-" ou "1.") e nível do item de lista, pelo estilo ou pela numeração; None se não for lista."""
        style = paragraph.style.name if paragraph.style is not None else ""
        by_style = LIST_STYLE.match(style)
        if by_style:
            symbol = "-" if by_style.group(1).lower() == "bullet" else "1."
            return symbol, max(int(by_style.group(2) or 1) - 1, 0)
        properties = paragraph._p.pPr
        numbering = properties.numPr if properties is not None else None
        if numbering is None or numbering.numId is None:
            return None
        level = numbering.ilvl.val if numbering.ilvl is not None else 0
        return self._numbering_format(numbering.numId.val, level), level

    def _numbering_format(self, num_id: int, level: int) -> str:
        """"-" para marcador e "1." para numeração, lido em numbering.xml; "-" se não achar."""
        if self._numbering is None:
            return "-"
        try:
            num = next(n for n in self._numbering.findall(qn("w:num")) if n.get(qn("w:numId")) == str(num_id))
            abstract_id = num.find(qn("w:abstractNumId")).get(qn("w:val"))
            abstract = next(a for a in self._numbering.findall(qn("w:abstractNum"))
                            if a.get(qn("w:abstractNumId")) == abstract_id)
            lvl = next(lv for lv in abstract.findall(qn("w:lvl")) if lv.get(qn("w:ilvl")) == str(level))
            fmt = lvl.find(qn("w:numFmt")).get(qn("w:val"))
            return "-" if fmt in ("bullet", "none") else "1."
        except (StopIteration, AttributeError):
            return "-"

    @staticmethod
    def _numbering_part(document: DocxDocument):
        """Raiz de numbering.xml, ou None se o documento não tiver numeração."""
        try:
            return document.part.numbering_part.element
        except (KeyError, NotImplementedError, AttributeError):
            return None

    @guarded()
    def _table(self, table: Table) -> str:
        """Tabela Markdown de table, com mescla horizontal e vertical; tabelas internas viram texto na célula."""
        rows: list[list[SpanCell]] = []
        owners: dict[int, tuple[int, int]] = {}
        header_rows = 0
        for row_index, tr in enumerate(table._tbl.tr_lst):
            row: list[SpanCell] = []
            properties = tr.trPr
            if properties is not None and properties.find(qn("w:tblHeader")) is not None and header_rows == row_index:
                header_rows += 1
            column = 0
            for tc in tr.tc_lst:
                span = tc.grid_span
                if tc.vMerge == "continue" and column in owners:
                    owner_row, owner_cell = owners[column]
                    cell = rows[owner_row][owner_cell]
                    rows[owner_row][owner_cell] = dataclasses.replace(cell, rowspan=cell.rowspan + 1)
                else:
                    owners[column] = (row_index, len(row))
                    row.append(SpanCell(self._cell_text(_Cell(tc, table)), colspan=span))
                column += span
            rows.append(row)
        return MarkdownTable.from_spanned(rows, header_rows=max(header_rows, 1)).render()

    def _cell_text(self, cell: _Cell) -> str:
        """Texto da célula: parágrafos em linhas e tabela interna como "a; b · c; d"."""
        lines = []
        for item in cell.iter_inner_content():
            if isinstance(item, Table):
                nested = [
                    "; ".join(dict.fromkeys(self._cell_text(inner) for inner in row.cells))
                    for row in item.rows
                ]
                lines.append(" · ".join(line for line in nested if line))
            else:
                text = self._inline(item)
                marker = self._list_marker(item)
                if text:
                    lines.append(f"{marker[0]} {text}" if marker else text)
        return "\n".join(lines)

    def _comments(self, document: DocxDocument) -> str:
        """Seção com os comentários de revisão (autor e texto); vazio se não houver ou falhar."""
        try:
            items = [f"- **{comment.author or 'Sem autor'}**: {' '.join(comment.text.split())}"
                     for comment in document.comments if comment.text.strip()]
        except Exception as error:
            logger.warning("comentários não lidos (%s: %s)", type(error).__name__, error)
            return ""
        return "## Comentários de revisão\n\n" + "\n".join(items) if items else ""


if __name__ == "__main__":
    from src.embedding.extract.errors import ConversionError

    logging.basicConfig(level=logging.CRITICAL)
    sample = _ROOT / "src/embedding/files_from_test/contrato_prestacao_servicos_logisticos.docx"
    markdown = DocxConverter().convert(sample.read_bytes())
    lines = markdown.splitlines()
    assert sum(line.startswith("# ") for line in lines) >= 10, "títulos"
    assert any(line.startswith("## ") for line in lines), "subtítulos"
    assert any(line.startswith("- ") for line in lines) and any(line.startswith("  - ") for line in lines), "listas"
    assert any(line.startswith("1. ") for line in lines), "lista numerada"
    assert "](https://example.com/condicoes-gerais-logistica)" in markdown, "link"
    assert "28 (vinte e oito)" in markdown and "45 (quarenta e cinco)" not in markdown, "revisão"
    assert "NOTA INTERNA OCULTA" not in markdown, "texto oculto"
    assert "Atualizar campo" not in markdown, "sumário automático"
    assert "| --- |" in markdown, "tabela"
    assert "## Comentários de revisão" in markdown and "**Lívia Moraes**" in markdown, "comentários"
    assert "[Imagem" in markdown, "imagem"
    assert " recebimento até a entrega ao destinatário final" in markdown, "palavra fragmentada"
    try:
        DocxConverter().convert(b"PK nao e docx")
    except ConversionError:
        pass
    else:
        raise AssertionError("DOCX inválido deveria virar ConversionError")
    print("docx_converter: ok")
