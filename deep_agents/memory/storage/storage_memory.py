"""Armazenamento da memória de conversas: os tipos de dados, o contrato dos backends e o `StorageMemory`.

Este módulo não importa nenhum backend: os backends (`local_csv.py`, `fake_vectorial.py`) é que importam
daqui o `MemoryRecord` e o `MemoryRepository`. Quem escolhe o backend é o `MemoryBuilder`, que entrega
o repositório pronto ao `StorageMemory`.
"""

from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path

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


class MemoryRepository(ABC):
    """Todo backend (CSV, vetorial, PostgreSQL, Pinecone…) implementa estes métodos."""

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
    """Gerencia a memória em armazenamento, sobre um `MemoryRepository` qualquer (hoje CSV e um vetorial
    fake; futuramente PostgreSQL e até Pinecone para memória vetorial). Acrescenta as regras comuns a
    todos os backends: validação do `role`, o resumo das sessões e os nomes dados às sessões.

    Os nomes e as sessões fixadas ficam em JSONs ao lado do banco (`titles_path`, `stars_path`); sem caminho,
    só em RAM."""

    def __init__(self, repository: MemoryRepository, titles_path: str | Path | None = None,
                 stars_path: str | Path | None = None) -> None:
        self._db_instance = repository
        self._stars_path = Path(stars_path) if stars_path else None
        self._stars: set[str] = self._load_stars()
        self._titles_path = Path(titles_path) if titles_path else None
        self._titles: dict[str, str] = self._load_titles()

    def _load_titles(self) -> dict[str, str]:
        if self._titles_path is None or not self._titles_path.exists():
            return {}
        try:
            data = json.loads(self._titles_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}

    def _save_titles(self) -> None:
        if self._titles_path is None:
            return
        if not self._titles:
            self._titles_path.unlink(missing_ok=True)
            return
        self._titles_path.write_text(json.dumps(self._titles, ensure_ascii=False, indent=2), encoding="utf-8")

    def rename_session(self, session_id: str, title: str) -> None:
        """Dá um nome à sessão; título vazio volta ao automático (a primeira mensagem)."""
        title = " ".join(title.split())[:80]
        if title:
            self._titles[session_id] = title
        else:
            self._titles.pop(session_id, None)
        self._save_titles()

    def _load_stars(self) -> set[str]:
        """IDs fixados gravados em disco; arquivo ausente ou ilegível vale como nenhum."""
        if self._stars_path is None or not self._stars_path.exists():
            return set()
        try:
            data = json.loads(self._stars_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            logger.exception("falha ao ler as sessões fixadas em %s", self._stars_path)
            return set()
        return {str(item) for item in data} if isinstance(data, list) else set()

    def _save_stars(self) -> None:
        """Grava os IDs fixados; sem nenhum, remove o arquivo."""
        if self._stars_path is None:
            return
        try:
            if not self._stars:
                self._stars_path.unlink(missing_ok=True)
                return
            self._stars_path.write_text(json.dumps(sorted(self._stars), indent=2), encoding="utf-8")
        except OSError:
            logger.exception("falha ao gravar as sessões fixadas em %s", self._stars_path)
            raise

    def star_session(self, session_id: str, starred: bool) -> None:
        """Fixa (`starred=True`) ou solta a sessão `session_id`."""
        before = set(self._stars)
        try:
            if starred:
                self._stars.add(session_id)
            else:
                self._stars.discard(session_id)
            self._save_stars()
        except OSError:
            self._stars = before
            raise

    def delete_messages(self, record_ids: Collection[str]) -> int:
        """Apaga as mensagens com os IDs `record_ids` e devolve quantas saíram."""
        try:
            return self._db_instance.delete_messages(record_ids)
        except Exception:
            logger.exception("falha ao apagar mensagens %s", list(record_ids))
            raise

    def delete_session(self, session_id: str) -> int:
        removed = self._db_instance.delete_session(session_id)
        if self._titles.pop(session_id, None) is not None:
            self._save_titles()
        if session_id in self._stars:
            self.star_session(session_id, False)
        return removed

    def delete_all(self) -> int:
        removed = self._db_instance.delete_all()
        self._titles.clear()
        self._save_titles()
        self._stars.clear()
        self._save_stars()
        return removed

    def get_message(self, record_id: str) -> MemoryRecord | None:
        """Busca pelo ID de uma mensagem."""
        return self._db_instance.get(record_id)

    def get_messages(self, session_id: str | None = None) -> list[MemoryRecord]:
        """Mensagens de uma sessão (ou de todas, sem session_id), na ordem da conversa."""
        return self._db_instance.list(session_id)

    def sessions(self) -> list[SessionInfo]:
        """Sessões existentes, da mais recente (última mensagem) para a mais antiga."""
        grouped: dict[str, list[MemoryRecord]] = {}
        for record in self.get_messages():
            grouped.setdefault(record.session_id, []).append(record)
        infos = [
            SessionInfo(
                id=session_id,
                count=len(records),
                updated_at=records[-1].created_at,
                preview=next((r.content for r in records if r.role == "human"), records[0].content),
                title=self._titles.get(session_id, ""),
                starred=session_id in self._stars,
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
