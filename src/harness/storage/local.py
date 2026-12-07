"""Backend local: um JSON por coleção em `collections/` e os binários em `files/`, dentro de `local_database/`."""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import threading
import time
import uuid
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

from src.harness.storage.base import AnyOf, Collection, StorageError

SCHEMA_VERSION = 1
_NAME = re.compile(r"^[a-z0-9][a-z0-9_]*$")
_MISSING = object()

logger = logging.getLogger(__name__)


class LocalJsonDatabase:
    """Coleções gravadas como `<root>/<nome>.json`; uma instância por nome, para que a trava de thread seja única."""

    def __init__(self, root: Path | str) -> None:
        self._root = Path(root)
        self._collections: dict[str, LocalJsonCollection] = {}
        self._lock = threading.Lock()

    def collection(self, name: str) -> Collection:
        """A coleção `name` (letras minúsculas, dígitos e `_`)."""
        if not _NAME.match(str(name)):
            logger.error("nome de coleção inválido: %r", name)
            raise StorageError(f"nome de coleção inválido: {name!r}")
        with self._lock:
            if name not in self._collections:
                self._collections[name] = LocalJsonCollection(self._root / f"{name}.json")
            return self._collections[name]


class LocalJsonCollection:
    """Um arquivo JSON com envelope `{collection, schema_version, updated_at, documents}`.

    Gravação atômica (temporário + `os.replace`) e trava por arquivo `.<nome>.lock`, que vale entre processos."""

    LOCK_TIMEOUT = 5.0
    STALE_AFTER = 30.0
    POLL = 0.05

    def __init__(self, path: Path | str) -> None:
        self._path = Path(path)
        self._lock = threading.RLock()
        self._depth = 0

    @property
    def name(self) -> str:
        """Nome da coleção (o do arquivo, sem `.json`)."""
        return self._path.stem

    def insert(self, document: Mapping[str, Any]) -> str:
        """Acrescenta `document`; `id` ausente ou repetido é `StorageError`."""
        document_id = document.get("id")
        if not isinstance(document_id, str) or not document_id:
            logger.error("documento sem id em %s", self.name)
            raise StorageError(f"documento sem id em {self.name}")
        with self._exclusive():
            documents = self._read()
            if any(item.get("id") == document_id for item in documents):
                logger.error("id repetido %s em %s", document_id, self.name)
                raise StorageError(f"id repetido {document_id} em {self.name}")
            documents.append(dict(document))
            self._write(documents)
        return document_id

    def get(self, document_id: str) -> dict[str, Any] | None:
        """O documento com esse id, ou None."""
        return next((item for item in self._read() if item.get("id") == document_id), None)

    def find(self, where: Mapping[str, Any]) -> list[dict[str, Any]]:
        """Documentos que casam com `where`, na ordem de inserção."""
        return [item for item in self._read() if self._matches(item, where)]

    def upsert(self, document_id: str, changes: Mapping[str, Any]) -> None:
        """Mescla `changes` no documento `document_id` ou cria um novo."""
        with self._exclusive():
            documents = self._read()
            current = next((item for item in documents if item.get("id") == document_id), None)
            if current is None:
                documents.append({"id": document_id, **changes})
            else:
                current.update({key: value for key, value in changes.items() if key != "id"})
            self._write(documents)

    def delete(self, where: Mapping[str, Any]) -> int:
        """Apaga o que casa com `where`; só regrava se algo saiu."""
        with self._exclusive():
            documents = self._read()
            kept = [item for item in documents if not self._matches(item, where)]
            removed = len(documents) - len(kept)
            if removed:
                self._write(kept)
        return removed

    def _read(self) -> list[dict[str, Any]]:
        """Documentos do arquivo; ausente é vazio, ilegível é `StorageError` (o arquivo fica intacto)."""
        try:
            text = self._path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return []
        except OSError as error:
            logger.exception("falha ao ler a coleção %s", self._path)
            raise StorageError(f"falha ao ler {self._path}: {error}") from error
        try:
            data = json.loads(text)
        except ValueError as error:
            logger.error("coleção corrompida %s: %s", self._path, error)
            raise StorageError(f"coleção corrompida: {self._path}") from error
        documents = data.get("documents") if isinstance(data, dict) else None
        if not isinstance(documents, list):
            logger.error("coleção sem lista documents: %s", self._path)
            raise StorageError(f"coleção sem lista documents: {self._path}")
        return documents

    def _write(self, documents: list[dict[str, Any]]) -> None:
        """Grava o envelope num temporário e troca pelo arquivo final."""
        envelope = {"collection": self.name, "schema_version": SCHEMA_VERSION,
                    "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "documents": documents}
        temporary = self._path.with_name(f".{self.name}.{uuid.uuid4().hex}.tmp")
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_text(json.dumps(envelope, ensure_ascii=False, indent=2), encoding="utf-8")
            self._replace(temporary)
        except (OSError, TypeError, ValueError) as error:
            temporary.unlink(missing_ok=True)
            logger.exception("falha ao gravar a coleção %s", self._path)
            raise StorageError(f"falha ao gravar {self._path}: {error}") from error

    def _replace(self, temporary: Path) -> None:
        """`os.replace` com novas tentativas: no Windows ele falha enquanto outro processo lê o arquivo."""
        deadline = time.monotonic() + self.LOCK_TIMEOUT
        while True:
            try:
                os.replace(temporary, self._path)
                return
            except PermissionError:
                if time.monotonic() >= deadline:
                    logger.error("arquivo ocupado, não foi possível substituir %s", self._path)
                    raise
                time.sleep(0.01)

    @contextmanager
    def _exclusive(self) -> Iterator[None]:
        """Trava de thread e de processo em volta de ler-alterar-gravar."""
        with self._lock:
            if self._depth:
                self._depth += 1
                try:
                    yield
                finally:
                    self._depth -= 1
                return
            lock_path = self._acquire()
            self._depth = 1
            try:
                yield
            finally:
                self._depth = 0
                lock_path.unlink(missing_ok=True)

    def _acquire(self) -> Path:
        """Cria `.<nome>.lock` com `O_EXCL`; trava abandonada há mais de `STALE_AFTER` é removida."""
        lock_path = self._path.with_name(f".{self.name}.lock")
        deadline = time.monotonic() + self.LOCK_TIMEOUT
        try:
            lock_path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            logger.exception("falha ao criar a pasta de %s", self._path)
            raise StorageError(f"falha ao criar a pasta de {self._path}: {error}") from error
        while True:
            try:
                os.close(os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                return lock_path
            except FileExistsError:
                if self._stale(lock_path):
                    logger.warning("trava abandonada removida: %s", lock_path)
                    lock_path.unlink(missing_ok=True)
                    continue
            except OSError as error:
                if not isinstance(error, PermissionError):
                    logger.exception("falha ao criar a trava %s", lock_path)
                    raise StorageError(f"falha ao criar a trava {lock_path}: {error}") from error
            if time.monotonic() >= deadline:
                logger.error("coleção ocupada por outro processo: %s", lock_path)
                raise StorageError(f"coleção ocupada por outro processo: {self._path}")
            time.sleep(self.POLL)

    def _stale(self, lock_path: Path) -> bool:
        """True se a trava existe e é mais velha que `STALE_AFTER`."""
        try:
            return time.time() - lock_path.stat().st_mtime > self.STALE_AFTER
        except OSError:
            return False

    @staticmethod
    def _matches(document: Mapping[str, Any], where: Mapping[str, Any]) -> bool:
        """Todos os campos iguais; `AnyOf` aceita qualquer um dos valores; campo ausente nunca casa."""
        for key, expected in where.items():
            value = document.get(key, _MISSING)
            if value is _MISSING:
                return False
            if isinstance(expected, AnyOf):
                if value not in expected.values:
                    return False
            elif value != expected:
                return False
        return True


class LocalFileStore:
    """Binários gravados em `<root>/<chave>`."""

    def __init__(self, root: Path | str) -> None:
        self._root = Path(root)

    def put(self, key: str, source: Path) -> int:
        """Copia `source` para a chave e devolve o tamanho."""
        target = self._path(key)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            return target.stat().st_size
        except OSError as error:
            logger.exception("falha ao gravar o arquivo %s", key)
            raise StorageError(f"falha ao gravar {key}: {error}") from error

    def read(self, key: str) -> bytes | None:
        """Conteúdo da chave, ou None se não existir."""
        target = self._path(key)
        try:
            return target.read_bytes()
        except FileNotFoundError:
            return None
        except OSError as error:
            logger.exception("falha ao ler o arquivo %s", key)
            raise StorageError(f"falha ao ler {key}: {error}") from error

    def delete(self, key: str) -> bool:
        """Apaga a chave; False se não existia."""
        target = self._path(key)
        try:
            target.unlink()
            return True
        except FileNotFoundError:
            return False
        except OSError as error:
            logger.exception("falha ao apagar o arquivo %s", key)
            raise StorageError(f"falha ao apagar {key}: {error}") from error

    def keys(self, prefix: str) -> list[str]:
        """Chaves (com `/`) que começam com `prefix`, em ordem."""
        if not self._root.is_dir():
            return []
        try:
            found = (path.relative_to(self._root).as_posix() for path in self._root.rglob("*") if path.is_file())
            return sorted(key for key in found if key.startswith(prefix))
        except OSError as error:
            logger.exception("falha ao listar %s", self._root)
            raise StorageError(f"falha ao listar {self._root}: {error}") from error

    def _path(self, key: str) -> Path:
        """Caminho real da chave; recusa vazio, `..`, `:`, `\\`, ocultos e o que sair da raiz."""
        parts = PurePosixPath(str(key)).parts if key else ()
        if (not parts or "\\" in str(key) or str(key).startswith("/")
                or any(part in ("", "..") or part.startswith(".") or ":" in part for part in parts)):
            logger.error("chave de arquivo inválida: %r", key)
            raise StorageError(f"chave de arquivo inválida: {key!r}")
        base = self._root.resolve()
        target = base.joinpath(*parts).resolve()
        if not target.is_relative_to(base):
            logger.error("chave fora da raiz: %r", key)
            raise StorageError(f"chave de arquivo inválida: {key!r}")
        return target
