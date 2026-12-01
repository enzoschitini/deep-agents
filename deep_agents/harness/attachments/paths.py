"""Quais arquivos do `/workspace/` podem virar anexo."""

from __future__ import annotations

import logging
from pathlib import Path, PurePosixPath

MOUNT = "/workspace/"
PACKAGE_DIR = Path(__file__).resolve().parents[1]
KINDS = {".html": "html", ".htm": "html", ".txt": "text", ".csv": "csv", ".pdf": "pdf", ".docx": "word", ".doc": "word"}
SECRET_SUFFIXES = {".key", ".pem"}
MAX_BYTES = 20 * 1024 * 1024

logger = logging.getLogger(__name__)


def resolve(virtual_path: object, root: Path = PACKAGE_DIR, max_bytes: int = MAX_BYTES) -> Path:
    """Devolve o arquivo real de um caminho `/workspace/...`.

    Levanta `ValueError` (com a razão em italiano) se estiver fora do workspace, for oculto ou chave,
    tiver formato não aceito, não existir ou passar de `max_bytes`."""
    text = str(virtual_path or "")
    if not text.startswith(MOUNT):
        raise ValueError("il percorso deve iniziare con /workspace/")
    parts = PurePosixPath(text[len(MOUNT):]).parts
    if not parts or any(part.startswith(".") or ":" in part or "\\" in part for part in parts):
        raise ValueError("percorso non consentito")
    suffix = Path(parts[-1]).suffix.lower()
    if suffix in SECRET_SUFFIXES or suffix not in KINDS:
        raise ValueError("formato non supportato: usa HTML, TXT, CSV, PDF o Word")
    try:
        base = root.resolve()
        target = base.joinpath(*parts).resolve()
        if not target.is_relative_to(base) or not target.is_file():
            raise ValueError("file non trovato")
        if target.stat().st_size > max_bytes:
            raise ValueError("file troppo grande")
    except OSError as error:
        logger.warning("falha ao ler %s: %s", text, error)
        raise ValueError("file non leggibile") from error
    return target
