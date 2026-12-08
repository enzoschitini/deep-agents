"""Tabela em Markdown (pipe table), usada por todos os conversores.

Como testar, na raiz do repositório:
    uv run python src/embedding/extract/common/table.py

Confere: escape de "|" e quebras de linha, linhas curtas e longas, cabeçalho múltiplo, mescla (colspan/rowspan)
e divisão em blocos com cabeçalho repetido. Esperado na última linha: "table: ok".
"""

import logging
import sys
from dataclasses import dataclass
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[4]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.embedding.extract.errors import ConversionError, guarded  # noqa: E402

logger = logging.getLogger("embedding.extract.table")


@dataclass(frozen=True)
class SpanCell:
    """Célula com mescla, como vem de DOCX e HTML.

    Parâmetros:
        text: texto da célula; colspan: colunas ocupadas (>= 1); rowspan: linhas ocupadas (>= 1).
    """

    text: str
    colspan: int = 1
    rowspan: int = 1

    def __post_init__(self) -> None:
        """Recusa mescla menor que 1."""
        if self.colspan < 1 or self.rowspan < 1:
            raise ConversionError(f"mescla inválida: colspan={self.colspan}, rowspan={self.rowspan}")


class MarkdownTable:
    """Monta uma tabela Markdown a partir de linhas de texto.

    Parâmetros:
        rows: linhas, cada uma uma lista de células; header_rows: quantas das primeiras linhas são cabeçalho.
    """

    def __init__(self, rows: list[list[str]], header_rows: int = 1) -> None:
        """Guarda as linhas; header_rows é limitado ao número de linhas."""
        self._rows = [[str(cell) if cell is not None else "" for cell in row] for row in rows]
        self._header_rows = max(1, min(header_rows, len(self._rows))) if self._rows else 0

    @classmethod
    @guarded()
    def from_spanned(cls, rows: list[list[SpanCell]], header_rows: int = 1) -> MarkdownTable:
        """Abre a mescla em grade: rowspan repete o valor abaixo; colspan repete no cabeçalho e deixa vazio no corpo."""
        grid: list[list[str | None]] = []
        for row_index, row in enumerate(rows):
            while len(grid) <= row_index:
                grid.append([])
            column = 0
            for cell in row:
                while column < len(grid[row_index]) and grid[row_index][column] is not None:
                    column += 1
                for down in range(cell.rowspan):
                    while len(grid) <= row_index + down:
                        grid.append([])
                    target = grid[row_index + down]
                    while len(target) < column + cell.colspan:
                        target.append(None)
                    target[column] = cell.text
                    for right in range(1, cell.colspan):
                        target[column + right] = cell.text if row_index < header_rows else ""
                column += cell.colspan
        return cls([[cell or "" for cell in row] for row in grid], header_rows)

    @guarded()
    def render(self, block_rows: int | None = None) -> str:
        """Texto da tabela; block_rows: divide o corpo em blocos desse tamanho, cada um com o cabeçalho."""
        rows = self._normalized_rows()
        if not rows:
            return ""
        width = len(rows[0])
        header = [" / ".join(dict.fromkeys(part for part in column if part)) for column in
                  zip(*rows[:self._header_rows])]
        body = rows[self._header_rows:]
        head = [self._line(header), self._line(["---"] * width)]
        if not block_rows or len(body) <= block_rows:
            return "\n".join(head + [self._line(row) for row in body])
        blocks = []
        for start in range(0, len(body), block_rows):
            blocks.append("\n".join(head + [self._line(row) for row in body[start:start + block_rows]]))
        return "\n\n".join(blocks)

    def _normalized_rows(self) -> list[list[str]]:
        """Linhas com células escapadas e todas com a largura do cabeçalho."""
        if not self._rows:
            return []
        width = max(len(self._rows[0]), 1)
        adjusted = 0
        result = []
        for row in self._rows:
            cells = [self._escape(cell) for cell in row]
            if len(cells) < width:
                if any(cells):
                    adjusted += 1
                cells += [""] * (width - len(cells))
            elif len(cells) > width:
                adjusted += 1
                cells = cells[:width - 1] + [" ".join(cell for cell in cells[width - 1:] if cell)]
            result.append(cells)
        if adjusted:
            logger.warning("%d linha(s) com número de colunas diferente do cabeçalho foram ajustadas", adjusted)
        return result

    @staticmethod
    def _escape(cell: str) -> str:
        """Célula numa linha só, com "|" escapado."""
        text = cell.replace("\r\n", "\n").replace("\r", "\n").strip()
        return text.replace("\\|", "|").replace("|", "\\|").replace("\n", "<br>")

    @staticmethod
    def _line(cells: list[str]) -> str:
        """Uma linha da tabela."""
        return "| " + " | ".join(cells) + " |"


if __name__ == "__main__":
    logging.basicConfig(level=logging.CRITICAL)
    simple = MarkdownTable([["A", "B"], ["1|2", "x\ny"], ["só"], ["a", "b", "c"]]).render()
    assert simple.splitlines() == [
        "| A | B |", "| --- | --- |", "| 1\\|2 | x<br>y |", "| só |  |", "| a | b c |"], simple
    double = MarkdownTable([["Grupo", "Grupo"], ["", "Valor"], ["x", "1"]], header_rows=2).render()
    assert double.splitlines()[0] == "| Grupo | Grupo / Valor |", double
    spanned = MarkdownTable.from_spanned([
        [SpanCell("Região", rowspan=2), SpanCell("Total", colspan=2)],
        [SpanCell("Q1"), SpanCell("Q2")],
        [SpanCell("Norte"), SpanCell("1"), SpanCell("2")],
    ]).render()
    assert spanned.splitlines()[2] == "| Região | Q1 | Q2 |", spanned
    assert spanned.splitlines()[0] == "| Região | Total | Total |", spanned
    body_span = MarkdownTable.from_spanned([[SpanCell("a"), SpanCell("b")], [SpanCell("x", colspan=2)]]).render()
    assert body_span.splitlines()[2] == "| x |  |", body_span
    blocks = MarkdownTable([["n"]] + [[str(i)] for i in range(5)]).render(block_rows=2)
    assert blocks.count("| n |") == 3 and blocks.count("| 4 |") == 1, blocks
    assert MarkdownTable([]).render() == ""
    try:
        SpanCell("x", colspan=0)
    except ConversionError:
        pass
    else:
        raise AssertionError("colspan 0 deveria ser recusado")
    print("table: ok")
