"""Cópias dos arquivos anexados e a ligação de cada um com a mensagem que o trouxe."""

from __future__ import annotations

import json
import logging
import re
import shutil
import threading
import uuid
from collections.abc import Collection
from pathlib import Path
from typing import Any

from deep_agents.attachments.paths import KINDS, MAX_BYTES, PACKAGE_DIR, resolve

DEFAULT_DIR = PACKAGE_DIR / "data" / "attachments"
INDEX = "index.json"
_ID = re.compile(r"^[0-9a-f]{32}$")

logger = logging.getLogger(__name__)


class AttachmentStore:
    """Guarda em `directory` uma cópia fixa de cada anexo. `workspace` é a pasta montada em `/workspace/`.

    O índice liga o ID da mensagem salva na memória aos dados dos arquivos dela."""

    def __init__(self, directory: Path | str = DEFAULT_DIR, workspace: Path | str = PACKAGE_DIR,
                 max_bytes: int = MAX_BYTES) -> None:
        self.directory = Path(directory)
        self.workspace = Path(workspace)
        self.max_bytes = max_bytes
        self._lock = threading.RLock()

    def capture(self, virtual_path: object, since: float | None = None) -> dict[str, Any] | None:
        """Copia o arquivo e devolve seus dados. None se o caminho não servir ou, com `since`, não mudou desde então."""
        try:
            source = resolve(virtual_path, self.workspace, self.max_bytes)
            if since is not None and source.stat().st_mtime < since:
                return None
            suffix = source.suffix.lower()
            ident = uuid.uuid4().hex
            self.directory.mkdir(parents=True, exist_ok=True)
            target = self.directory / f"{ident}{suffix}"
            shutil.copyfile(source, target)
            return {"id": ident, "name": source.name, "kind": KINDS[suffix], "size": target.stat().st_size,
                    "path": str(virtual_path)}
        except ValueError as error:
            logger.info("anexo recusado (%s): %s", virtual_path, error)
        except OSError:
            logger.exception("falha ao copiar o anexo %s", virtual_path)
        return None

    def link(self, record_id: str, files: list[dict[str, Any]]) -> None:
        """Associa os anexos `files` à mensagem `record_id`."""
        if not files:
            return
        try:
            with self._lock:
                index = self._load()
                index[record_id] = files
                self._save(index)
        except OSError:
            logger.exception("falha ao registrar os anexos da mensagem %s", record_id)
            raise

    def for_records(self, record_ids: Collection[str]) -> dict[str, list[dict[str, Any]]]:
        """Anexos das mensagens pedidas (só as que têm algum)."""
        with self._lock:
            index = self._load()
        return {ident: index[ident] for ident in record_ids if ident in index}

    def get(self, file_id: str) -> tuple[dict[str, Any], Path] | None:
        """Dados e cópia de um anexo ligado a alguma mensagem; None se o ID não existir."""
        if not _ID.match(str(file_id)):
            return None
        with self._lock:
            index = self._load()
        for files in index.values():
            for meta in files:
                if meta.get("id") == file_id:
                    path = self.directory / f"{file_id}{Path(str(meta.get('name'))).suffix.lower()}"
                    return (meta, path) if path.is_file() else None
        return None

    def prune(self, record_ids: Collection[str]) -> None:
        """Esquece os anexos de mensagens que não existem mais e apaga as cópias sem dono."""
        try:
            with self._lock:
                if not self.directory.exists():
                    return
                index = {ident: files for ident, files in self._load().items() if ident in record_ids}
                self._save(index)
                kept = {meta.get("id") for files in index.values() for meta in files}
                for path in self.directory.iterdir():
                    if _ID.match(path.stem) and path.stem not in kept:
                        path.unlink(missing_ok=True)
        except OSError:
            logger.exception("falha ao limpar os anexos")

    def _load(self) -> dict[str, list[dict[str, Any]]]:
        path = self.directory / INDEX
        if not path.exists():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            logger.exception("índice de anexos ilegível: %s", path)
            return {}
        return data if isinstance(data, dict) else {}

    def _save(self, index: dict[str, list[dict[str, Any]]]) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        temporary = self.directory / f"{INDEX}.tmp"
        temporary.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.directory / INDEX)
