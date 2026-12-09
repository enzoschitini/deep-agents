"""Quebra de Markdown em chunks que seguem a estrutura do texto (tamanhos em caracteres). Sem modelo nem tokenizer.

Primeiro sai o que a extração deixa e não é conteúdo (marcadores de página e de imagem, <br>, <sup>, <u>). Depois o
corte tenta, nesta ordem: entre seções, entre parágrafos, entre linhas, entre palavras. Seções curtas vão juntas até
encher o chunk, e um pedaço que sobraria com menos de 1/4 dele (a frase antes de uma tabela, um título) é colado no
vizinho. Um chunk que continua uma seção leva o caminho de títulos na frente; um que continua uma tabela leva o
cabeçalho dela. Por isso um chunk pode passar um pouco de CHUNK_SIZE.

Como testar, na raiz do repositório:
    uv run python src/embedding/text_split.py
    uv run python src/embedding/text_split.py ARQUIVO        (mostra os chunks de um arquivo seu; nada é gravado)
    $env:DEEP_AGENTS_LOG_LEVEL="INFO"; uv run python src/embedding/text_split.py   (mostra os logs das etapas)

Confere: limpeza dos marcadores, seções juntas, títulos no texto, continuação com contexto e título sem corpo.
Esperado na última linha: "text_split: ok". Sem custo de API.
"""

import logging
import re
import sys
from io import BytesIO
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import Language, RecursiveCharacterTextSplitter

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.embedding.config import CHUNK_OVERLAP, CHUNK_SIZE, HEADING_SEPARATOR  # noqa: E402
from src.logging import LogManager  # noqa: E402

logger = logging.getLogger("embedding.MarkdownChunker")

NOISE = re.compile(
    r"<!--\s*(?:página \d+|Start of picture text|End of picture text)\s*-->"
    r"|^> \[Página \d+: [^\]]*\]$|^[ \t]*[-*+][ \t]*$",
    re.MULTILINE,
)
LINE_BREAK_TAG = re.compile(r"<br\s*/?>")
INLINE_TAG = re.compile(r"</?(?:sup|sub|u)>")
BLANK_LINES = re.compile(r"\n\s*\n+")
HEADING = re.compile(r"^(#{1,6})\s+(.+)$")
TABLE_SEPARATOR = re.compile(r"^\|[\s:|-]+\|\s*$")


class MarkdownChunker:
    """Quebra Markdown em chunks nos limites de seções e parágrafos, juntando o que for curto.

    Parâmetros:
        chunk_size: tamanho alvo em caracteres; juntar um pedaço curto pode levar até 25% a mais.
        chunk_overlap: caracteres repetidos entre pedaços seguidos.
    """

    def __init__(self, chunk_size: int = CHUNK_SIZE, chunk_overlap: int = CHUNK_OVERLAP) -> None:
        """Monta o splitter com os ajustes recebidos."""
        try:
            self.chunk_size = chunk_size
            self._splitter = RecursiveCharacterTextSplitter.from_language(
                Language.MARKDOWN,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                add_start_index=True,
            )
        except Exception:
            logger.exception("failed to build the splitter (size=%s, overlap=%s)", chunk_size, chunk_overlap)
            raise

    def clean(self, markdown: str) -> str:
        """Markdown sem marcadores de extração; <br> vira quebra de linha (espaço dentro de tabela)."""
        try:
            lines = [LINE_BREAK_TAG.sub(" " if line.startswith("|") else "\n", line)
                     for line in NOISE.sub("", markdown).split("\n")]
            return BLANK_LINES.sub("\n\n", INLINE_TAG.sub("", "\n".join(lines))).strip()
        except Exception:
            logger.exception("failed to clean the markdown")
            raise

    def split(self, markdown: str) -> list[Document]:
        """Limpa, corta e devolve os chunks já com o contexto no texto, sem metadados."""
        try:
            text = self.clean(markdown)
            spans = [(piece.metadata["start_index"], piece.metadata["start_index"] + len(piece.page_content))
                     for piece in self._splitter.create_documents([text])]
            chunks = [Document(page_content=self._with_context(text, begin, end))
                      for begin, end in self._join_short(text, spans)]
            logger.info("%d chunks (limit %d characters)", len(chunks), self.chunk_size)
            return chunks
        except Exception:
            logger.exception("failed to chunk the markdown")
            raise

    def heading_path(self, markdown: str, position: int) -> str:
        """Títulos das seções abertas antes de position, ex.: 'Trocas e devoluções > Prazos de reembolso'."""
        try:
            titles: dict[int, str] = {}
            fenced = False
            for line in markdown[:position].split("\n"):
                if line.startswith("```"):
                    fenced = not fenced
                heading = None if fenced else HEADING.match(line)
                if heading:
                    level = len(heading[1])
                    titles = {key: title for key, title in titles.items() if key < level}
                    titles[level] = heading[2].strip()
            return HEADING_SEPARATOR.join(titles[key] for key in sorted(titles))
        except Exception:
            logger.exception("failed to build the heading path")
            raise

    def table_header(self, markdown: str, position: int) -> str:
        """Cabeçalho da tabela que está aberta em position; vazio se position não continua uma tabela."""
        try:
            rows: list[str] = []
            for line in reversed(markdown[:position].rstrip("\n").split("\n")):
                if not line.startswith("|"):
                    break
                rows.insert(0, line)
            if len(rows) >= 2 and TABLE_SEPARATOR.match(rows[1]):
                return "\n".join(rows[:2])
            return ""
        except Exception:
            logger.exception("failed to build the table header")
            raise

    def _join_short(self, text: str, spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
        """Cola no vizinho os trechos (início, fim) com menos de 1/4 do chunk, até 25% acima do tamanho.

        Um trecho que é só título nunca é colado no anterior: ele espera o texto que vem depois.
        """
        try:
            joined: list[tuple[int, int]] = []
            for begin, end in spans:
                if joined:
                    first, last = joined[-1]
                    short = min(last - first, end - begin) < self.chunk_size // 4
                    fits = end - first <= self.chunk_size * 5 // 4
                    if short and fits and not self._only_headings(text[begin:end]):
                        joined[-1] = (first, end)
                        continue
                joined.append((begin, end))
            return joined
        except Exception:
            logger.exception("failed to join the short pieces")
            raise

    @staticmethod
    def _only_headings(content: str) -> bool:
        """True se o trecho é só título, sem corpo."""
        try:
            return all(HEADING.match(line) for line in content.split("\n") if line.strip())
        except Exception:
            logger.exception("failed to inspect a piece")
            raise

    def _with_context(self, text: str, begin: int, end: int) -> str:
        """Trecho do texto com o caminho de títulos e o cabeçalho de tabela que ele continua."""
        try:
            content = text[begin:end]
            first_line = content.split("\n", 1)[0]
            if begin == 0 or HEADING.match(first_line):
                return content
            if first_line.startswith("|") and not TABLE_SEPARATOR.match(first_line):
                header = self.table_header(text, begin)
                if header:
                    content = f"{header}\n{content}"
            path = self.heading_path(text, begin)
            return f"{path}\n{content}" if path else content
        except Exception:
            logger.exception("failed to add the context to a chunk")
            raise


def _show(path: Path) -> None:
    """Imprime os chunks de um arquivo, sem gravar nada."""
    from src.extract.extractor import FileContentExtractor

    markdown = FileContentExtractor(BytesIO(path.read_bytes()), path.suffix).extract()["file_content"]
    chunks = MarkdownChunker().split(markdown)
    for index, chunk in enumerate(chunks):
        print(f"{'=' * 70}\nCHUNK {index}  |  {len(chunk.page_content)} characters\n{'-' * 70}\n{chunk.page_content}")
    print(f"{'=' * 70}\n{len(chunks)} chunks")


if __name__ == "__main__":
    LogManager().setup()
    sys.stdout.reconfigure(encoding="utf-8")

    if len(sys.argv) > 1:
        _show(Path(sys.argv[1]))
        sys.exit(0)

    SAMPLE = (
        "<!-- página 1 -->\n\n# Manual\n\nComo a loja atende.\n\n## Canais\n\nLoja, site e<br>WhatsApp.\n\n"
        "<!-- página 2 -->\n\n## Trocas\n\n" + "O cliente pode trocar em até 30 dias. " * 12 + "\n\n## Anexos\n"
    )
    chunks = [chunk.page_content for chunk in MarkdownChunker(300, 40).split(SAMPLE)]
    assert chunks[0] == "# Manual\n\nComo a loja atende.\n\n## Canais\n\nLoja, site e\nWhatsApp.", chunks[0]
    assert chunks[1].startswith("## Trocas\n\nO cliente"), chunks[1]
    assert chunks[2].startswith("Manual > Trocas\n"), chunks[2]
    assert "## Anexos" in chunks[-1] and not any("<" in chunk for chunk in chunks), chunks

    table = "# Preços\n\n| Item | Valor |\n|---|---|\n" + "".join(f"| item {n} | {n} |\n" for n in range(30))
    rows = [chunk.page_content for chunk in MarkdownChunker(200, 0).split(table)]
    assert len(rows) > 2 and all("| Item | Valor |" in chunk and "Preços" in chunk for chunk in rows), rows
    assert all(f"| item {n} | {n} |" in "\n".join(rows) for n in range(30))

    long_title = "## Cláusulas\n\n" + "palavra " * 100
    assert all("Cláusulas" in chunk.page_content for chunk in MarkdownChunker(200, 0).split(long_title))
    assert MarkdownChunker().split("<!-- página 1 -->") == []
    print("text_split: ok")
