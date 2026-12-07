"""Mensagens da memória gravadas numa `Collection` (hoje o JSON local; amanhã uma tabela ou coleção de banco real)."""

from __future__ import annotations

import logging
import re
import uuid
from collections.abc import Collection
from datetime import datetime, timezone
from typing import Any

from src.harness.memory.storage.storage_memory import MemoryRecord, MemoryRepository
from src.harness.storage import base
from src.harness.storage.base import AnyOf

FIELDS = ("id", "session_id", "role", "content", "created_at")

logger = logging.getLogger(__name__)


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.lower()))


class CollectionMemoryRepository(MemoryRepository):
    """Uma mensagem por documento, com os campos de `MemoryRecord`."""

    def __init__(self, messages: base.Collection) -> None:
        self._messages = messages

    def save(self, session_id: str, role: str, content: str) -> MemoryRecord:
        """Grava a mensagem com id curto e data ISO em UTC."""
        record = MemoryRecord(id=uuid.uuid4().hex[:8], session_id=session_id, role=role, content=content.strip(),
                              created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
        try:
            self._messages.insert(vars(record))
        except base.StorageError:
            logger.exception("falha ao gravar a mensagem da sessão %s", session_id)
            raise
        return record

    def get(self, record_id: str) -> MemoryRecord | None:
        """A mensagem com esse id, ou None."""
        try:
            document = self._messages.get(record_id)
        except base.StorageError:
            logger.exception("falha ao ler a mensagem %s", record_id)
            raise
        return self._record(document) if document is not None else None

    def list(self, session_id: str | None = None) -> list[MemoryRecord]:
        """Mensagens (da sessão, se informada) na ordem em que foram gravadas."""
        try:
            documents = self._messages.find({} if session_id is None else {"session_id": session_id})
        except base.StorageError:
            logger.exception("falha ao listar as mensagens da sessão %s", session_id)
            raise
        return [self._record(document) for document in documents]

    def search(self, query: str, limit: int = 5) -> list[MemoryRecord]:
        """Relevância = quantas palavras da consulta aparecem na mensagem."""
        wanted = _tokens(query)
        scored = [(len(wanted & _tokens(record.content)), record) for record in self.list()]
        scored = [(score, record) for score, record in scored if score > 0]
        scored.sort(key=lambda pair: (-pair[0], pair[1].created_at))
        return [record for _, record in scored[:limit]]

    def delete_session(self, session_id: str) -> int:
        """Apaga as mensagens da sessão."""
        return self._delete({"session_id": session_id})

    def delete_messages(self, record_ids: Collection[str]) -> int:
        """Apaga as mensagens com esses ids."""
        return self._delete({"id": AnyOf(record_ids)})

    def delete_all(self) -> int:
        """Apaga todas as mensagens."""
        return self._delete({})

    def _delete(self, where: dict[str, Any]) -> int:
        try:
            return self._messages.delete(where)
        except base.StorageError:
            logger.exception("falha ao apagar mensagens (%s)", where)
            raise

    @staticmethod
    def _record(document: dict[str, Any]) -> MemoryRecord:
        """Só os campos de `MemoryRecord`; campos extras do documento são ignorados."""
        return MemoryRecord(**{field: str(document.get(field, "")) for field in FIELDS})
