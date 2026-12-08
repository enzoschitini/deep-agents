"""CSV/TSV e planilhas (XLSX, XLS, XML) em tabelas Markdown.

CSV: detecta o separador, mantém células com quebra de linha e não descarta linhas; a tabela sai em blocos de
CSV_BLOCK_ROWS linhas, cada um com o cabeçalho, para que cada pedaço do embedding se explique sozinho.

Como testar, na raiz do repositório:
    uv run python src/embedding/extract/converters/table_converter.py

Confere: o CSV de teste com todas as 4.206 linhas e 27 colunas, separadores ";" "," e tab, célula com quebra de
linha e "|", e uma planilha XLSX com duas abas. Esperado na última linha: "table_converter: ok".
"""

import csv
import io
import logging
import sys
from collections import Counter
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[4]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import pandas as pd  # noqa: E402

from src.embedding.extract.common.table import MarkdownTable  # noqa: E402
from src.embedding.extract.common.text import decode_text  # noqa: E402
from src.embedding.extract.errors import ConversionError, guarded  # noqa: E402

logger = logging.getLogger("embedding.extract.table_converter")

CSV_BLOCK_ROWS = 100
SNIFF_BYTES = 64 * 1024
DELIMITERS = ";,\t|"


class DelimitedTextConverter:
    """Converte texto delimitado (CSV, TSV) em tabela Markdown."""

    @guarded()
    def convert(self, data: bytes) -> str:
        """Tabela Markdown de data, em blocos de CSV_BLOCK_ROWS linhas com o cabeçalho repetido."""
        text = decode_text(data)
        reader = csv.reader(io.StringIO(text, newline=""), self._dialect(text[:SNIFF_BYTES]))
        rows = [row for row in reader if any(cell.strip() for cell in row)]
        if not rows:
            return ""
        logger.info("CSV lido: %d linhas de dados, %d colunas", len(rows) - 1, len(rows[0]))
        return MarkdownTable(rows).render(block_rows=CSV_BLOCK_ROWS)

    @staticmethod
    def _dialect(sample: str) -> type[csv.Dialect] | csv.Dialect:
        """Dialeto do CSV pela amostra; se o Sniffer falhar, o separador mais frequente da primeira linha."""
        try:
            return csv.Sniffer().sniff(sample, delimiters=DELIMITERS)
        except csv.Error:
            first_line = sample.split("\n", 1)[0]
            counts = Counter(char for char in first_line if char in DELIMITERS)
            delimiter = counts.most_common(1)[0][0] if counts else ","

            class Fallback(csv.excel):
                """Dialeto padrão com o separador encontrado."""

            Fallback.delimiter = delimiter
            return Fallback


class SpreadsheetConverter:
    """Converte planilha em Markdown: uma seção ## por aba, cada uma com a sua tabela.

    Parâmetros:
        kind: "xlsx", "xls" ou "xml".
    """

    def __init__(self, kind: str) -> None:
        """Guarda o tipo da planilha; tipo desconhecido é recusado."""
        if kind not in ("xlsx", "xls", "xml"):
            raise ConversionError(f"tipo de planilha desconhecido: {kind}")
        self._kind = kind

    @guarded()
    def convert(self, data: bytes) -> str:
        """Markdown da planilha data; .xls que não é planilha de verdade é lido como texto delimitado."""
        if self._kind == "xml":
            return self._frame_table(pd.read_xml(io.BytesIO(data), dtype=str))
        try:
            engine = "openpyxl" if self._kind == "xlsx" else "xlrd"
            sheets = pd.read_excel(io.BytesIO(data), sheet_name=None, dtype=str, engine=engine)
        except Exception as error:
            if self._kind != "xls":
                raise
            logger.warning("XLS não lido como planilha (%s); tentando como texto delimitado", type(error).__name__)
            return DelimitedTextConverter().convert(data)
        parts = []
        for name, frame in sheets.items():
            table = self._frame_table(frame)
            if table:
                parts.append(f"## {name}\n\n{table}" if len(sheets) > 1 else table)
        return "\n\n".join(parts)

    @staticmethod
    def _frame_table(frame: pd.DataFrame) -> str:
        """Tabela Markdown de frame, sem linhas e colunas totalmente vazias."""
        frame = frame.dropna(how="all").dropna(axis=1, how="all").fillna("")
        if frame.empty:
            return ""
        header = ["" if str(column).startswith("Unnamed:") else str(column) for column in frame.columns]
        rows = [header] + frame.astype(str).values.tolist()
        return MarkdownTable(rows).render(block_rows=CSV_BLOCK_ROWS)


if __name__ == "__main__":
    logging.basicConfig(level=logging.CRITICAL)
    sample = _ROOT / "src/embedding/files_from_test/pedidos_2025.csv"
    markdown = DelimitedTextConverter().convert(sample.read_bytes())
    body = [line for line in markdown.splitlines() if line.startswith("| ") and not line.startswith("| ---")]
    blocks = markdown.split("\n\n")
    assert len(body) - len(blocks) == 4206, (len(body), len(blocks))
    assert all(block.splitlines()[1].count("---") == 27 for block in blocks)
    assert "<br>" in markdown, "célula com quebra de linha"
    for delimiter in (";", ",", "\t"):
        raw = delimiter.join(["id", "obs"]) + "\n1" + delimiter + '"linha 1\nlinha 2 | fim"\n\n2' + delimiter + "x\n"
        table = DelimitedTextConverter().convert(raw.encode("utf-8"))
        assert table.splitlines() == ["| id | obs |", "| --- | --- |", "| 1 | linha 1<br>linha 2 \\| fim |",
                                      "| 2 | x |"], (delimiter, table)
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        pd.DataFrame({"a": [1, None], "b": ["x", "y"]}).to_excel(writer, sheet_name="Vendas", index=False)
        pd.DataFrame({"c": ["z"]}).to_excel(writer, sheet_name="Notas", index=False)
    workbook = SpreadsheetConverter("xlsx").convert(buffer.getvalue())
    assert "## Vendas" in workbook and "## Notas" in workbook and "| 1 | x |" in workbook, workbook
    print("table_converter: ok")
