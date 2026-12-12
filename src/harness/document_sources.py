"""Arquivos consultados num turno: o ranking por score e a ligação deles com a resposta gravada.

Como testar, na raiz do repositório (sem custo, sem rede):
    uv run --with pytest python -m pytest tests/test_document_sources.py
"""

from __future__ import annotations

import logging
from collections.abc import Collection, Iterable
from typing import Any

from src.storage import base
from src.storage.base import AnyOf

logger = logging.getLogger(__name__)


def rank_documents(payloads: Iterable[Any]) -> list[dict[str, Any]]:
    """Um item `{file_id, file_name, score}` por arquivo, com o maior score dos seus trechos, do maior ao menor.
    `payloads` são as listas de trechos publicadas pelas buscas do turno."""
    try:
        best: dict[str, dict[str, Any]] = {}
        for payload in payloads:
            for item in payload if isinstance(payload, (list, tuple)) else [payload]:
                if not isinstance(item, dict):
                    continue
                file_id, file_name = str(item.get("file_id") or ""), str(item.get("file_name") or "")
                key = file_id or file_name
                score = float(item.get("score") or 0.0)
                if key and (key not in best or score > best[key]["score"]):
                    best[key] = {"file_id": file_id, "file_name": file_name or file_id, "score": score}
        return sorted(best.values(), key=lambda document: document["score"], reverse=True)
    except Exception:
        logger.exception("failed to rank the consulted documents")
        raise


class DocumentSourceStore:
    """Guarda os arquivos consultados por cada resposta, uma linha `{id: message_id, documents}` em `records`."""

    def __init__(self, records: base.Collection) -> None:
        self._records = records

    def link(self, record_id: str, documents: list[dict[str, Any]]) -> None:
        """Associa `documents` à mensagem `record_id`."""
        try:
            self._records.upsert(record_id, {"documents": documents})
        except base.StorageError:
            logger.exception("failed to register the documents of message %s", record_id)
            raise

    def for_records(self, record_ids: Collection[str]) -> dict[str, list[dict[str, Any]]]:
        """Documentos das mensagens pedidas (só as que têm algum)."""
        try:
            return {row["id"]: row.get("documents") or [] for row in self._records.find({"id": AnyOf(record_ids)})}
        except base.StorageError:
            logger.exception("failed to read the consulted documents")
            raise

    def prune(self, record_ids: Collection[str]) -> None:
        """Esquece os documentos de mensagens que não existem mais."""
        try:
            wanted = set(record_ids)
            orphans = [row["id"] for row in self._records.find({}) if row["id"] not in wanted]
            if orphans:
                self._records.delete({"id": AnyOf(orphans)})
        except base.StorageError:
            logger.exception("failed to clean up the consulted documents")
