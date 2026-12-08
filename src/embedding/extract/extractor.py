"""Extração do conteúdo de arquivos já formatado em Markdown (títulos, listas, tabelas), para o embedding.

Só biblioteca: sem CLI, sem teste, sem configuração de log (quem usa decide).
    FileContentExtractor(BytesIO(dados), "pdf").extract()  ->  {"file_content": "<markdown>"}

Para testar o fluxo (uma pasta, um arquivo ou o teste rápido) veja runner.py, nesta mesma pasta;
os testes automatizados ficam em tests/test_extractor.py.
Os logs seguem o logger "embedding.extract.extractor"; o conteúdo dos arquivos nunca vai para o log.
"""

import logging
import time
from collections.abc import Callable
from io import BytesIO

from src.embedding.extract.common.text import tidy_markdown
from src.embedding.extract.converters.base import DocumentConverter
from src.embedding.extract.converters.docx_converter import DocxConverter
from src.embedding.extract.converters.html_converter import HtmlConverter
from src.embedding.extract.converters.pdf_converter import PdfConverter
from src.embedding.extract.converters.pptx_converter import PptxConverter
from src.embedding.extract.converters.table_converter import (
    DelimitedTextConverter,
    SpreadsheetConverter,
)
from src.embedding.extract.converters.text_converter import (
    JsonConverter,
    MarkdownFileConverter,
    PlainTextConverter,
)
from src.embedding.extract.errors import (
    UnsupportedFormatError,
    guarded,
)

logger = logging.getLogger("embedding.extract.extractor")

CONVERTERS: dict[str, Callable[[], DocumentConverter]] = {
    "pdf": PdfConverter,
    "docx": DocxConverter,
    "html": HtmlConverter,
    "htm": HtmlConverter,
    "txt": PlainTextConverter,
    "md": MarkdownFileConverter,
    "markdown": MarkdownFileConverter,
    "csv": DelimitedTextConverter,
    "tsv": DelimitedTextConverter,
    "xlsx": lambda: SpreadsheetConverter("xlsx"),
    "xls": lambda: SpreadsheetConverter("xls"),
    "xml": lambda: SpreadsheetConverter("xml"),
    "pptx": PptxConverter,
    "json": JsonConverter,
}
LEGACY_FORMATS = {"doc": "docx", "ppt": "pptx"}


class FileContentExtractor:
    """Extrai o conteúdo de um arquivo como Markdown, escolhendo o conversor pela extensão.

    Parâmetros:
        file_bytes: conteúdo do arquivo (lido desde o início); file_extension: extensão, com ou sem ponto.
    """

    def __init__(self, file_bytes: BytesIO, file_extension: str) -> None:
        """Guarda o arquivo e escolhe o conversor; extensão sem conversor levanta UnsupportedFormatError."""
        self._file_bytes = file_bytes
        self._extension = file_extension.lower().lstrip(".")
        self._converter = self._converter_for(self._extension)

    @staticmethod
    @guarded(UnsupportedFormatError)
    def _converter_for(extension: str) -> DocumentConverter:
        """Conversor da extensão; .doc e .ppt são recusados com a dica de salvar no formato novo."""
        name = extension.lower().lstrip(".")
        if name in LEGACY_FORMATS:
            raise UnsupportedFormatError(
                f"formato .{name} (binário antigo) não suportado: salve o arquivo como .{LEGACY_FORMATS[name]}")
        if name not in CONVERTERS:
            raise UnsupportedFormatError(f"formato não suportado: .{name} (aceitos: {', '.join(sorted(CONVERTERS))})")
        return CONVERTERS[name]()

    @guarded()
    def extract(self) -> dict[str, str]:
        """{"file_content": markdown} do arquivo; levanta ConversionError se ele não puder ser lido."""
        started = time.perf_counter()
        self._file_bytes.seek(0)
        data = self._file_bytes.read()
        content = tidy_markdown(self._converter.convert(data))
        elapsed = time.perf_counter() - started
        logger.info("extraído .%s: %d bytes -> %d caracteres em %.1f s", self._extension, len(data),
                    len(content), elapsed)
        if not content.strip():
            logger.warning("arquivo .%s sem conteúdo extraível (%d bytes)", self._extension, len(data))
        return {"file_content": content}
