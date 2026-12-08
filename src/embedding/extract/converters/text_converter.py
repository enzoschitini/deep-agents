"""Texto puro, Markdown e JSON em Markdown.

TXT: lê a codificação certa, tira cabeçalho e rodapé repetidos em cada página (\\f), converte tabelas desenhadas
com +---+ e blocos separados por tabulação, marca títulos sublinhados (=== e ---) e junta linhas quebradas.

Como testar, na raiz do repositório:
    uv run python src/embedding/extract/converters/text_converter.py

Confere, na ata de teste (Windows-1252): título, seções, tabela, pendências, falas reunidas numa linha, sem
cabeçalho/rodapé de página; e Markdown e JSON (válido e inválido). Esperado na última linha: "text_converter: ok".
"""

import json
import logging
import math
import re
import sys
from collections import Counter
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[4]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.embedding.extract.common.table import MarkdownTable  # noqa: E402
from src.embedding.extract.common.text import decode_text  # noqa: E402
from src.embedding.extract.errors import ConversionError, guarded  # noqa: E402

logger = logging.getLogger("embedding.extract.text")

INVISIBLE = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff"), None) | {0xA0: " ", 0x202F: " "}
FURNITURE_LINES = 3
FURNITURE_SHARE = 0.6
UNDERLINE = re.compile(r"^\s*(=+|-+)\s*$")
GRID_BORDER = re.compile(r"^\s*\+[-=+:]+\+\s*$")
GRID_ROW = re.compile(r"^\s*\|.*\|\s*$")
HEADING = re.compile(r"^#{1,6} ")
NO_JOIN_START = re.compile(r"^([\[\-*#|+]|\d+[.)]\s)")
SENTENCE_END = (".", ":", "!", "?", ";")
JOIN_SHARE = 0.75
RULE_CHARS = set("_-=~. ")
COLUMNS = re.compile(r"\S {2,}\S.*\S {2,}\S")
MIN_UNDERLINE = 3


class PlainTextConverter:
    """Converte texto puro (TXT) em Markdown."""

    @guarded()
    def convert(self, data: bytes) -> str:
        """Markdown do texto data."""
        text = decode_text(data).replace("\r\n", "\n").replace("\r", "\n").translate(INVISIBLE)
        pages = text.split("\f")
        if len(pages) > 1:
            pages = self._strip_page_furniture(pages)
        lines = self._join_pages(pages)
        lines = self._convert_grid_tables(lines)
        lines = self._mark_headings(lines)
        lines = self._reflow(lines)
        return "\n".join(re.sub(r"\t+", " · ", line.strip() if "\t" in line else line) for line in lines)

    @guarded()
    def _strip_page_furniture(self, pages: list[str]) -> list[str]:
        """pages sem as linhas do topo e do pé que se repetem (números trocados por #) em 60% das páginas."""
        def key(line: str) -> str:
            """Linha comparável entre páginas: espaços reduzidos e dígitos como #."""
            return re.sub(r"\d", "#", " ".join(line.split()))

        edges = []
        for page in pages:
            filled = [index for index, line in enumerate(page.split("\n")) if line.strip()]
            edges.append(set(filled[:FURNITURE_LINES] + filled[-FURNITURE_LINES:]))
        counts: Counter[str] = Counter()
        for page, positions in zip(pages, edges):
            lines = page.split("\n")
            counts.update({key(lines[index]) for index in positions})
        filled_pages = sum(1 for page in pages if page.strip())
        repeated = {text for text, count in counts.items()
                    if count >= max(2, math.ceil(filled_pages * FURNITURE_SHARE))}
        if not repeated:
            return pages
        cleaned = []
        for page, positions in zip(pages, edges):
            lines = page.split("\n")
            cleaned.append("\n".join(line for index, line in enumerate(lines)
                                     if not (index in positions and key(line) in repeated)))
        logger.info("cabeçalho/rodapé de página removidos: %d padrão(ões)", len(repeated))
        return cleaned

    @staticmethod
    def _join_pages(pages: list[str]) -> list[str]:
        """Linhas do texto inteiro; uma frase cortada pela quebra de página continua na linha seguinte."""
        lines: list[str] = []
        for page in pages:
            current = page.split("\n")
            while current and not current[0].strip():
                current.pop(0)
            while current and not current[-1].strip():
                current.pop()
            if not current:
                continue
            if lines and lines[-1].rstrip().endswith(SENTENCE_END):
                lines.append("")
            elif lines and not lines[-1].strip():
                pass
            elif lines and current[0].strip() and not current[0].startswith((" ", "\t")):
                lines.append("")
            lines.extend(current)
        return lines

    @guarded()
    def _convert_grid_tables(self, lines: list[str]) -> list[str]:
        """lines com tabelas +---+ e blocos separados por tabulação trocados por tabelas Markdown."""
        result: list[str] = []
        index = 0
        while index < len(lines):
            end = index
            while end < len(lines) and (GRID_BORDER.match(lines[end]) or GRID_ROW.match(lines[end])):
                end += 1
            if end - index >= 3 and any(GRID_ROW.match(line) for line in lines[index:end]):
                result.extend(self._grid_table(lines[index:end]))
                index = end
                continue
            end = index
            while end < len(lines) and lines[end].strip() and "\t" in lines[end]:
                end += 1
            if end - index >= 2:
                block = self._tab_block(lines[index:end])
                if block is not None:
                    result.extend(block)
                    index = end
                    continue
            result.append(lines[index])
            index += 1
        return result

    @staticmethod
    def _grid_table(block: list[str]) -> list[str]:
        """Tabela Markdown de um bloco +---+; linhas entre bordas internas formam uma só linha da tabela."""
        header_rows = 0
        groups: list[list[list[str]]] = [[]]
        for line in block:
            if GRID_BORDER.match(line):
                if "=" in line and not header_rows:
                    header_rows = sum(len(group) for group in groups)
                groups.append([])
            else:
                groups[-1].append([cell.strip() for cell in line.strip()[1:-1].split("|")])
        groups = [group for group in groups if group]
        multi_line = len(groups) > 2 and any(len(group) > 1 for group in groups)
        if multi_line:
            rows = [[" ".join(part for part in column if part) for column in zip(*group)] for group in groups]
            header_rows = 1
        else:
            rows = [row for group in groups for row in group]
        return ["", *MarkdownTable(rows, header_rows=max(header_rows, 1)).render().split("\n"), ""]

    @staticmethod
    def _tab_block(block: list[str]) -> list[str] | None:
        """Bloco separado por tabulação como lista "chave: valor" ou tabela; None se as colunas não baterem."""
        rows = [re.split(r"\t+", line.strip()) for line in block]
        widths = {len(row) for row in rows}
        if len(widths) != 1 or widths.pop() < 2:
            return None
        if all(row[0].endswith(":") for row in rows):
            return [f"- **{row[0]}** {' '.join(row[1:])}" for row in rows]
        return ["", *MarkdownTable(rows).render().split("\n"), ""]

    @guarded()
    def _mark_headings(self, lines: list[str]) -> list[str]:
        """Linha sublinhada com === vira #, com --- vira ##, linha isolada em maiúsculas vira ##; molduras saem."""
        result: list[str] = []
        for index, line in enumerate(lines):
            underline = UNDERLINE.match(line)
            if underline and len(line.strip()) >= MIN_UNDERLINE:
                previous = result[-1].strip() if result else ""
                if previous and not HEADING.match(previous) and not previous.startswith("|"):
                    level = "#" if underline.group(1).startswith("=") else "##"
                    result[-1] = f"{level} {previous}"
                continue
            stripped = line.strip()
            before = lines[index - 1].strip() if index else ""
            after = lines[index + 1].strip() if index + 1 < len(lines) else ""
            if not before and not after and self._is_caps_title(stripped):
                result.append(f"## {stripped}")
                continue
            result.append(line)
        return result

    @staticmethod
    def _is_caps_title(text: str) -> bool:
        """Se text parece um título em maiúsculas (curto, só letras maiúsculas, sem marcador de lista)."""
        letters = [char for char in text if char.isalpha()]
        return (4 <= len(text) <= 90 and len(letters) >= 4 and all(char.isupper() for char in letters)
                and not NO_JOIN_START.match(text))

    @guarded()
    def _reflow(self, lines: list[str]) -> list[str]:
        """Junta a linha seguinte quando a atual chega perto da largura de quebra e a seguinte continua.

        Não junta: linhas de uma palavra só (ex.: URL), linhas em colunas, títulos, tabelas e itens de lista.
        """
        lengths = sorted(len(line.rstrip()) for line in lines
                         if line.strip() and not HEADING.match(line) and not line.startswith("|"))
        if not lengths:
            return lines
        width = lengths[min(len(lengths) - 1, int(len(lengths) * 0.9))]
        result: list[str] = []
        last_physical = ""
        for line in lines:
            joinable = (result and last_physical and len(last_physical.rstrip()) >= width * JOIN_SHARE
                        and line.strip() and "\t" not in line and "\t" not in last_physical
                        and " " in last_physical.strip() and not COLUMNS.search(last_physical.strip())
                        and not set(last_physical.strip()) <= RULE_CHARS
                        and not NO_JOIN_START.match(line.strip())
                        and not HEADING.match(result[-1]) and not result[-1].startswith("|"))
            if joinable:
                result[-1] = f"{result[-1].rstrip()} {line.strip()}"
            else:
                indent = len(line) - len(line.lstrip(" "))
                result.append(line.lstrip(" ") if indent >= 4 else line.rstrip())
            last_physical = line
        return result


class MarkdownFileConverter:
    """Markdown já é o formato de saída: só lê a codificação certa e as quebras de linha."""

    @guarded()
    def convert(self, data: bytes) -> str:
        """Texto de data com quebras de linha \\n."""
        return decode_text(data).replace("\r\n", "\n").replace("\r", "\n")


class JsonConverter:
    """JSON como bloco de código formatado."""

    @guarded()
    def convert(self, data: bytes) -> str:
        """Bloco ```json com data indentado; JSON inválido vira ConversionError."""
        try:
            content = json.loads(decode_text(data))
        except json.JSONDecodeError as error:
            raise ConversionError(f"JSON inválido (linha {error.lineno}, coluna {error.colno})") from error
        return "```json\n" + json.dumps(content, indent=2, ensure_ascii=False) + "\n```"


if __name__ == "__main__":
    logging.basicConfig(level=logging.CRITICAL)
    sample = _ROOT / "src/embedding/files_from_test/ata_reuniao_diretoria_2025-11.txt"
    markdown = PlainTextConverter().convert(sample.read_bytes())
    lines = markdown.splitlines()
    assert "# ATA DA 11ª REUNIÃO ORDINÁRIA DA DIRETORIA EXECUTIVA - 2025" in lines, lines[:12]
    assert "## PARTICIPANTES" in lines and "## PAUTA" in lines
    assert "| Filial | UF | Pedidos | OTIF % | Receita (R$ mil) |" in lines
    assert "| RESPONSÁVEL | AÇÃO | PRAZO |" in lines
    assert "- **Data:** 06/11/2025 (quinta-feira)" in lines
    assert not any("Página" in line and " de 9" in line for line in lines), "rodapé"
    assert not any(line.startswith("Ata DIREX") for line in lines), "cabeçalho"
    assert any(line.startswith("[09:37:20] CAS:") and "OTIF da filial caiu para 88%." in line for line in lines)
    assert not any(line.startswith("    ") for line in lines), "recuo viraria bloco de código"
    assert any(line.startswith("https://intranet.example/") and line.endswith("usuario=diretoria") for line in lines)
    assert any(line.startswith("#001 ") and line.endswith("TENTATIVA DE ROUBO") for line in lines), "colunas"
    assert MarkdownFileConverter().convert(b"# T\r\n\r\ntexto") == "# T\n\ntexto"
    assert JsonConverter().convert(b'{"a": [1, "\xc3\xa7"]}') == '```json\n{\n  "a": [\n    1,\n    "ç"\n  ]\n}\n```'
    try:
        JsonConverter().convert(b"{quebrado")
    except ConversionError:
        pass
    else:
        raise AssertionError("JSON inválido deveria virar ConversionError")
    print("text_converter: ok")
