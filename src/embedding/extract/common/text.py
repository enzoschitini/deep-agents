"""Leitura de bytes como texto e acabamento do Markdown final.

Como testar, na raiz do repositório:
    uv run python src/embedding/extract/common/text.py

Confere: BOM UTF-8 e UTF-16, UTF-8 sem BOM, Windows-1252 e o acabamento (espaços no fim, linhas em branco
repetidas, blocos de código preservados). Esperado na última linha: "text: ok".
"""

import codecs
import logging
import re
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[4]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.embedding.extract.errors import guarded  # noqa: E402

logger = logging.getLogger("embedding.extract.text")

FENCE = re.compile(r"^\s*(```|~~~)")


@guarded()
def decode_text(data: bytes) -> str:
    """Texto de data: BOM UTF-8, BOM UTF-16, UTF-8, Windows-1252 e, por último, Latin-1 (com aviso)."""
    if data.startswith(codecs.BOM_UTF8):
        return data[len(codecs.BOM_UTF8):].decode("utf-8", errors="replace")
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16", errors="replace")
    for encoding in ("utf-8", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    logger.warning("codificação não reconhecida; lido como latin-1")
    return data.decode("latin-1")


@guarded()
def tidy_markdown(text: str) -> str:
    """Tira espaços no fim das linhas (fora de blocos de código), junta 3+ linhas em branco e termina com uma quebra."""
    lines = []
    inside_code = False
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if FENCE.match(line):
            inside_code = not inside_code
        lines.append(line if inside_code else line.rstrip())
    result = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip("\n")
    return result + "\n" if result else ""


if __name__ == "__main__":
    logging.basicConfig(level=logging.CRITICAL)
    assert decode_text(codecs.BOM_UTF8 + "ação".encode()) == "ação"
    assert decode_text("ação".encode("utf-16")) == "ação"
    assert decode_text("ação".encode()) == "ação"
    assert decode_text("ação – ok".encode("cp1252")) == "ação – ok"
    assert decode_text(b"\x81\x8d") == "\x81\x8d"
    tidy = tidy_markdown("# T  \n\n\n\ntexto \n```\ncódigo  \n```\n\n")
    assert tidy == "# T\n\ntexto\n```\ncódigo  \n```\n", repr(tidy)
    assert tidy_markdown("  \n\n") == ""
    print("text: ok")
