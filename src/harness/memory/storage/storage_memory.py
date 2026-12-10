"""Armazenamento da memória de conversas: os tipos de dados, o contrato dos backends e o `StorageMemory`.

Este módulo não importa nenhum backend: os backends (`collection_messages.py`, `fake_vectorial.py`) é que importam
daqui o `MemoryRecord` e o `MemoryRepository`. Quem escolhe o backend é o `MemoryBuilder`, que entrega
o repositório pronto ao `StorageMemory`.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from collections.abc import Collection
from dataclasses import dataclass

from src.storage import base

logger = logging.getLogger(__name__)

ROLES = ("human", "ai")  # quem escreveu a mensagem (mesmos nomes do LangChain)


@dataclass(frozen=True)
class MemoryRecord:
    """Uma mensagem de uma conversa."""
    id: str
    session_id: str
    role: str        # "human" (usuário) ou "ai" (agente)
    content: str
    created_at: str  # ISO 8601, UTC


@dataclass(frozen=True)
class SessionInfo:
    """Resumo de uma sessão, para listar e escolher (calculado a partir das mensagens)."""
    id: str
    count: int          # número de mensagens
    updated_at: str     # data da última mensagem
    preview: str        # primeira mensagem do usuário
    title: str = ""      # nome dado pelo usuário (vazio = usa o `preview`)
    starred: bool = False   # fixada pelo usuário
    folder: str = ""         # pasta escolhida pelo usuário (vazio = solta)


class MemoryRepository(ABC):
    """Todo backend (coleção, vetorial, PostgreSQL, Pinecone…) implementa estes métodos."""

    @abstractmethod
    def save(self, session_id: str, role: str, content: str) -> MemoryRecord:
        """Grava uma mensagem e devolve o registro criado."""

    @abstractmethod
    def get(self, record_id: str) -> MemoryRecord | None:
        """Busca uma mensagem pelo ID."""

    @abstractmethod
    def list(self, session_id: str | None = None) -> list[MemoryRecord]:
        """Mensagens (da sessão, se informada), na ordem em que foram trocadas."""

    @abstractmethod
    def search(self, query: str, limit: int = 5) -> list[MemoryRecord]:
        """Mensagens mais relevantes para a consulta, da mais à menos relevante."""

    @abstractmethod
    def delete_session(self, session_id: str) -> int:
        """Apaga todas as mensagens da sessão. Devolve quantas foram apagadas."""

    @abstractmethod
    def delete_messages(self, record_ids: Collection[str]) -> int:
        """Apaga as mensagens com esses IDs. Devolve quantas foram apagadas."""

    @abstractmethod
    def delete_all(self) -> int:
        """Apaga todas as mensagens de todas as sessões. Devolve quantas foram apagadas."""


class StorageMemory:
    """Gerencia a memória sobre um `MemoryRepository` qualquer (coleção local, vetorial fake; amanhã um banco real).
    Acrescenta as regras comuns a todos: validação do `role`, o resumo das sessões e o nome, a estrela e a pasta de
    cada sessão, que ficam na coleção `sessions` (um documento `{id, title, starred, folder}` por sessão)."""

    def __init__(self, repository: MemoryRepository, sessions: base.Collection) -> None:
        self._db_instance = repository
        self._sessions = sessions

    def rename_session(self, session_id: str, title: str) -> None:
        """Dá um nome à sessão; título vazio volta ao automático (a primeira mensagem)."""
        try:
            self._sessions.upsert(session_id, {"title": " ".join(title.split())[:80]})
        except base.StorageError:
            logger.exception("failed to rename session %s", session_id)
            raise

    def star_session(self, session_id: str, starred: bool) -> None:
        """Fixa (`starred=True`) ou solta a sessão `session_id`."""
        try:
            self._sessions.upsert(session_id, {"starred": bool(starred)})
        except base.StorageError:
            logger.exception("failed to pin session %s", session_id)
            raise

    def set_folder(self, session_ids: Collection[str], folder: str) -> None:
        """Põe as sessões na pasta `folder`; nome vazio tira da pasta."""
        try:
            name = " ".join(folder.split())[:80]
            for session_id in session_ids:
                self._sessions.upsert(session_id, {"folder": name})
        except base.StorageError:
            logger.exception("failed to move sessions %s to a folder", list(session_ids))
            raise

    def _session_meta(self) -> dict[str, dict]:
        """Nome, estrela e pasta de cada sessão, por id."""
        try:
            return {str(item.get("id")): item for item in self._sessions.find({})}
        except base.StorageError:
            logger.exception("failed to read the session data")
            raise

    def delete_messages(self, record_ids: Collection[str]) -> int:
        """Apaga as mensagens com os IDs `record_ids` e devolve quantas saíram."""
        try:
            return self._db_instance.delete_messages(record_ids)
        except Exception:
            logger.exception("failed to delete messages %s", list(record_ids))
            raise

    def delete_session(self, session_id: str) -> int:
        """Apaga as mensagens da sessão, o nome e a estrela dela."""
        try:
            removed = self._db_instance.delete_session(session_id)
            self._sessions.delete({"id": session_id})
            return removed
        except Exception:
            logger.exception("failed to delete session %s", session_id)
            raise

    def delete_all(self) -> int:
        """Apaga todas as mensagens e os dados de todas as sessões."""
        try:
            removed = self._db_instance.delete_all()
            self._sessions.delete({})
            return removed
        except Exception:
            logger.exception("failed to delete all sessions")
            raise

    def get_message(self, record_id: str) -> MemoryRecord | None:
        """Busca pelo ID de uma mensagem."""
        return self._db_instance.get(record_id)

    def get_messages(self, session_id: str | None = None) -> list[MemoryRecord]:
        """Mensagens de uma sessão (ou de todas, sem session_id), na ordem da conversa."""
        return self._db_instance.list(session_id)

    def sessions(self) -> list[SessionInfo]:
        """Sessões existentes, da mais recente (última mensagem) para a mais antiga."""
        meta = self._session_meta()
        grouped: dict[str, list[MemoryRecord]] = {}
        for record in self.get_messages():
            grouped.setdefault(record.session_id, []).append(record)
        infos = [
            SessionInfo(
                id=session_id,
                count=len(records),
                updated_at=records[-1].created_at,
                preview=next((r.content for r in records if r.role == "human"), records[0].content),
                title=str(meta.get(session_id, {}).get("title") or ""),
                starred=bool(meta.get(session_id, {}).get("starred")),
                folder=str(meta.get(session_id, {}).get("folder") or ""),
            )
            for session_id, records in grouped.items()
        ]
        return sorted(infos, key=lambda s: s.updated_at, reverse=True)

    def save_message(self, session_id: str, role: str, content: str) -> MemoryRecord:
        """Salva uma mensagem (`role` = "human" ou "ai") e devolve o registro, com o ID gerado."""
        if role not in ROLES:
            raise ValueError(f"role inválido: {role!r} (use {ROLES})")
        return self._db_instance.save(session_id, role, content)

    def search_messages(self, query: str, limit: int = 5) -> list[MemoryRecord]:
        """Mensagens mais relevantes para a consulta."""
        return self._db_instance.search(query, limit)
