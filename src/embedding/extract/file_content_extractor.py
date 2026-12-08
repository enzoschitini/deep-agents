"""Extração do conteúdo de arquivos já formatado em Markdown (títulos, listas, tabelas), para o embedding.

Uso no código (o contrato de antes continua):
    FileContentExtractor(BytesIO(dados), "pdf").extract()  ->  {"file_content": "<markdown>"}

Como testar, na raiz do repositório:
    uv run python -m src.embedding.extract.file_content_extractor              # todos os arquivos de teste
    uv run python -m src.embedding.extract.file_content_extractor ARQUIVO      # um arquivo, mostra o início
    uv run python -m src.embedding.extract.file_content_extractor --out PASTA  # grava os .md em outra pasta

Cada arquivo extraído é gravado como <nome>.md na raiz do repositório (ou na pasta de --out).
    uv run python -m src.embedding.extract.file_content_extractor --test       # teste rápido da fachada

Mostra, por arquivo: caracteres, títulos, linhas de tabela e segundos; sai com código 1 se algum falhar.
O --test confere: extensão com e sem ponto, .doc/.ppt recusados com dica, formato desconhecido recusado,
leitura desde o início do BytesIO e o contrato {"file_content": ...}. Esperado: "file_content_extractor: ok".
Os logs seguem DEEP_AGENTS_LOG_LEVEL (padrão WARNING); o conteúdo dos arquivos nunca vai para o log.
"""

import argparse
import logging
import sys
import time
from collections.abc import Callable
from io import BytesIO
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.embedding.extract.common.text import tidy_markdown  # noqa: E402
from src.embedding.extract.converters.base import DocumentConverter  # noqa: E402
from src.embedding.extract.converters.docx_converter import DocxConverter  # noqa: E402
from src.embedding.extract.converters.html_converter import HtmlConverter  # noqa: E402
from src.embedding.extract.converters.pdf_converter import PdfConverter  # noqa: E402
from src.embedding.extract.converters.pptx_converter import PptxConverter  # noqa: E402
from src.embedding.extract.converters.table_converter import (  # noqa: E402
    DelimitedTextConverter,
    SpreadsheetConverter,
)
from src.embedding.extract.converters.text_converter import (  # noqa: E402
    JsonConverter,
    MarkdownFileConverter,
    PlainTextConverter,
)
from src.embedding.extract.errors import (  # noqa: E402
    ExtractionError,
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
TEST_FILES = _ROOT / "src/embedding/files_from_test"
PREVIEW_CHARS = 1500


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


def run_cli(argv: list[str] | None = None) -> int:
    """Extrai os arquivos pedidos (padrão: a pasta de teste) e mostra um resumo; devolve o código de saída."""
    from src.logging.manager import LogManager

    parser = argparse.ArgumentParser(description="Extrai arquivos em Markdown.")
    parser.add_argument("paths", nargs="*", type=Path, default=[TEST_FILES], help="arquivos ou pastas")
    parser.add_argument("--out", type=Path, default=_ROOT,
                        help="pasta onde gravar um .md por arquivo (padrão: raiz do repositório)")
    arguments = parser.parse_args(argv)
    LogManager().setup()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    files = sorted(file for path in arguments.paths
                   for file in ([path] if path.is_file() else path.iterdir() if path.is_dir() else [])
                   if file.is_file())
    if not files:
        print("nenhum arquivo encontrado")
        return 1
    arguments.out.mkdir(parents=True, exist_ok=True)
    failures = 0
    for file in files:
        started = time.perf_counter()
        try:
            content = FileContentExtractor(BytesIO(file.read_bytes()), file.suffix).extract()["file_content"]
        except (ExtractionError, OSError) as error:
            failures += 1
            print(f"{file.name:<48} FALHOU: {type(error).__name__}: {error}")
            continue
        lines = content.splitlines()
        headings = sum(1 for line in lines if line.startswith("#") and line.lstrip("#").startswith(" "))
        table_rows = sum(1 for line in lines if line.startswith("|"))
        print(f"{file.name:<48} {len(content):>9,} caracteres  {headings:>4} títulos  "
              f"{table_rows:>6} linhas de tabela  {time.perf_counter() - started:>6.1f} s")
        target = arguments.out / f"{file.stem}.md"
        try:
            target.write_text(content, encoding="utf-8")
        except OSError as error:
            failures += 1
            logger.error("falha ao gravar %s: %s: %s", target, type(error).__name__, error)
        if len(files) == 1:
            print("\n" + content[:PREVIEW_CHARS])
    print(f"\nMarkdown gravado em: {arguments.out.resolve()}")
    return 1 if failures else 0


def _self_test() -> None:
    """Teste rápido da fachada, sem arquivos de teste."""
    from src.embedding.extract.errors import ConversionError

    logging.basicConfig(level=logging.CRITICAL)
    data = BytesIO("# Título\r\n\r\n\r\n\r\ntexto  \r\n".encode())
    data.read()
    assert FileContentExtractor(data, ".MD").extract() == {"file_content": "# Título\n\ntexto\n"}
    assert FileContentExtractor(BytesIO(b"a;b\n1;2\n"), "csv").extract()["file_content"].startswith("| a | b |")
    for extension, hint in (("doc", ".docx"), ("ppt", ".pptx"), ("exe", "formato não suportado")):
        try:
            FileContentExtractor(BytesIO(b""), extension)
        except UnsupportedFormatError as error:
            assert isinstance(error, ValueError) and hint in str(error), error
        else:
            raise AssertionError(f".{extension} deveria ser recusado")
    try:
        FileContentExtractor(BytesIO(b"{quebrado"), "json").extract()
    except ConversionError:
        pass
    else:
        raise AssertionError("JSON inválido deveria virar ConversionError")
    print("file_content_extractor: ok")


if __name__ == "__main__":
    if "--test" in sys.argv[1:]:
        _self_test()
        raise SystemExit(0)
    raise SystemExit(run_cli())
