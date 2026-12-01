"""Converte um `.docx` em HTML simples para a pré-visualização (títulos, parágrafos, listas, tabelas, negrito...)."""

from __future__ import annotations

import logging
import re
import zipfile
from html import escape
from pathlib import Path
from xml.etree import ElementTree

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
DOCUMENT = "word/document.xml"
MAX_XML = 20 * 1024 * 1024
_HEADING = re.compile(r"^(?:Heading|Titolo|Ttulo|Titulo)([1-6])$", re.IGNORECASE)
MARKS = (("b", "strong"), ("i", "em"), ("u", "u"), ("strike", "s"))

logger = logging.getLogger(__name__)


def docx_to_html(path: Path) -> str:
    """HTML do corpo do documento em `path`, com o texto escapado. `ValueError` se não for um `.docx` legível."""
    try:
        with zipfile.ZipFile(path) as archive:
            if archive.getinfo(DOCUMENT).file_size > MAX_XML:
                raise ValueError("documento troppo grande per l'anteprima")
            data = archive.read(DOCUMENT)
        if b"<!DOCTYPE" in data:
            raise ValueError("documento non valido")
        body = ElementTree.fromstring(data).find(f"{W}body")
        return _blocks(body) if body is not None else ""
    except (OSError, KeyError, zipfile.BadZipFile, ElementTree.ParseError) as error:
        logger.warning("docx ilegível %s: %s", path.name, error)
        raise ValueError("non è un documento Word leggibile") from error


def _blocks(parent: ElementTree.Element) -> str:
    output: list[str] = []
    items: list[str] = []
    for child in parent:
        if child.tag == f"{W}p" and child.find(f"{W}pPr/{W}numPr") is not None:
            items.append(f"<li>{_runs(child)}</li>")
            continue
        if items:
            output.append(f"<ul>{''.join(items)}</ul>")
            items = []
        if child.tag == f"{W}p":
            output.append(_paragraph(child))
        elif child.tag == f"{W}tbl":
            output.append(_table(child))
    if items:
        output.append(f"<ul>{''.join(items)}</ul>")
    return "".join(output)


def _paragraph(node: ElementTree.Element) -> str:
    text = _runs(node)
    style = node.find(f"{W}pPr/{W}pStyle")
    name = style.get(f"{W}val", "") if style is not None else ""
    heading = _HEADING.match(name)
    tag = f"h{heading.group(1)}" if heading else "h1" if name.lower() == "title" else "p"
    return f"<{tag}>{text}</{tag}>" if text else ""


def _runs(paragraph: ElementTree.Element) -> str:
    parts: list[str] = []
    for run in paragraph.iter(f"{W}r"):
        text = ""
        for piece in run:
            if piece.tag == f"{W}t":
                text += escape(piece.text or "")
            elif piece.tag == f"{W}tab":
                text += " "
            elif piece.tag in (f"{W}br", f"{W}cr"):
                text += "<br>"
        if not text:
            continue
        for mark, tag in MARKS:
            found = run.find(f"{W}rPr/{W}{mark}")
            if found is not None and found.get(f"{W}val") not in ("0", "false", "none"):
                text = f"<{tag}>{text}</{tag}>"
        parts.append(text)
    return "".join(parts)


def _table(table: ElementTree.Element) -> str:
    rows = "".join(
        "<tr>" + "".join(f"<td>{_blocks(cell)}</td>" for cell in row.findall(f"{W}tc")) + "</tr>"
        for row in table.findall(f"{W}tr"))
    return f"<table>{rows}</table>"
