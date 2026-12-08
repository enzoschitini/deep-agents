"""Cópias dos arquivos anexados e a ligação de cada um com a mensagem que o trouxe."""

from __future__ import annotations

import logging
import re
import uuid
from collections import defaultdict
from collections.abc import Collection
from pathlib import Path
from typing import Any

from src.harness.attachments.paths import KINDS, MAX_BYTES, resolve
from src.storage import base
from src.storage.base import AnyOf

PREFIX = "attachments/"
_ID = re.compile(r"^[0-9a-f]{32}$")

logger = logging.getLogger(__name__)


class AttachmentStore:
    """Guarda uma cópia fixa de cada anexo em `files` e uma linha `{id, name, kind, size, path, message_id}` em
    `records`. `workspace` é a pasta montada em `/workspace/`."""

    def __init__(self, records: base.Collection, files: base.FileStore, workspace: Path | str,
                 max_bytes: int = MAX_BYTES) -> None:
        self._records = records
        self._files = files
        self.workspace = Path(workspace)
        self.max_bytes = max_bytes

    def capture(self, virtual_path: object, since: float | None = None) -> dict[str, Any] | None:
        """Copia o arquivo e devolve seus dados. None se o caminho não servir ou, com `since`, não mudou desde então."""
        try:
            source = resolve(virtual_path, self.workspace, self.max_bytes)
            if since is not None and source.stat().st_mtime < since:
                return None
            ident = uuid.uuid4().hex
            size = self._files.put(self._key({"id": ident, "name": source.name}), source)
            return {"id": ident, "name": source.name, "kind": KINDS[source.suffix.lower()], "size": size,
                    "path": str(virtual_path)}
        except ValueError as error:
            logger.info("attachment refused (%s): %s", virtual_path, error)
        except (OSError, base.StorageError):
            logger.exception("failed to copy attachment %s", virtual_path)
        return None

    def link(self, record_id: str, files: list[dict[str, Any]]) -> None:
        """Associa os anexos `files` à mensagem `record_id`."""
        try:
            for meta in files:
                self._records.insert({**meta, "message_id": record_id})
        except base.StorageError:
            logger.exception("failed to register the attachments of message %s", record_id)
            raise

    def for_records(self, record_ids: Collection[str]) -> dict[str, list[dict[str, Any]]]:
        """Anexos das mensagens pedidas (só as que têm algum), sem o campo `message_id`."""
        try:
            found = self._records.find({"message_id": AnyOf(record_ids)})
        except base.StorageError:
            logger.exception("failed to read the attachments")
            raise
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in found:
            meta = dict(row)
            grouped[str(meta.pop("message_id"))].append(meta)
        return dict(grouped)

    def get(self, file_id: str) -> tuple[dict[str, Any], bytes] | None:
        """Dados e conteúdo de um anexo ligado a alguma mensagem; None se o ID não existir ou a cópia faltar."""
        if not _ID.match(str(file_id)):
            return None
        try:
            row = self._records.get(file_id)
            if row is None:
                return None
            body = self._files.read(self._key(row))
        except base.StorageError:
            logger.exception("failed to read attachment %s", file_id)
            raise
        if body is None:
            return None
        meta = {key: value for key, value in row.items() if key != "message_id"}
        return meta, body

    def prune(self, record_ids: Collection[str]) -> None:
        """Esquece os anexos de mensagens que não existem mais e apaga as cópias sem dono."""
        try:
            wanted = set(record_ids)
            orphans = {row["message_id"] for row in self._records.find({}) if row.get("message_id") not in wanted}
            if orphans:
                self._records.delete({"message_id": AnyOf(orphans)})
            kept = {self._key(row) for row in self._records.find({})}
            for key in self._files.keys(PREFIX):
                if key not in kept:
                    self._files.delete(key)
        except base.StorageError:
            logger.exception("failed to clean up the attachments")

    @staticmethod
    def _key(meta: dict[str, Any]) -> str:
        """Chave da cópia: `attachments/<id><extensão do nome>`."""
        return f"{PREFIX}{meta['id']}{Path(str(meta.get('name'))).suffix.lower()}"
