"""Quais arquivos do `/workspace/` podem virar anexo."""

from __future__ import annotations

import logging
from pathlib import Path, PurePosixPath

MOUNT = "/workspace/"
KINDS = {".html": "html", ".htm": "html", ".txt": "text", ".csv": "csv", ".pdf": "pdf", ".docx": "word", ".doc": "word"}
SECRET_SUFFIXES = {".key", ".pem"}
MAX_BYTES = 20 * 1024 * 1024

logger = logging.getLogger(__name__)


def resolve(virtual_path: object, root: Path, max_bytes: int = MAX_BYTES) -> Path:
    """Devolve o arquivo real de um caminho `/workspace/...`.

    Levanta `ValueError` (com a razão em inglês) se estiver fora do workspace, for oculto ou chave,
    tiver formato não aceito, não existir ou passar de `max_bytes`."""
    text = str(virtual_path or "")
    if not text.startswith(MOUNT):
        raise ValueError("the path must start with /workspace/")
    parts = PurePosixPath(text[len(MOUNT):]).parts
    if not parts or any(part.startswith(".") or ":" in part or "\\" in part for part in parts):
        raise ValueError("path not allowed")
    suffix = Path(parts[-1]).suffix.lower()
    if suffix in SECRET_SUFFIXES or suffix not in KINDS:
        raise ValueError("unsupported format: use HTML, TXT, CSV, PDF or Word")
    try:
        base = root.resolve()
        target = base.joinpath(*parts).resolve()
        if not target.is_relative_to(base) or not target.is_file():
            raise ValueError("file not found")
        if target.stat().st_size > max_bytes:
            raise ValueError("file too large")
    except OSError as error:
        logger.warning("failed to read %s: %s", text, error)
        raise ValueError("file unreadable") from error
    return target
