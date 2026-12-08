"""Portas da persistência: o que o domínio usa para gravar, sem saber se o destino é pasta local ou banco real."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol


class StorageError(Exception):
    """Falha ao ler ou gravar no armazenamento (arquivo corrompido, trava ocupada, id repetido, chave inválida)."""


@dataclass(frozen=True, init=False)
class AnyOf:
    """Valor de filtro que casa com qualquer um dos `values` (equivale a `IN` / `$in`)."""

    values: tuple[Any, ...]

    def __init__(self, values: Iterable[Any]) -> None:
        object.__setattr__(self, "values", tuple(values))


class Collection(Protocol):
    """Uma tabela ou coleção de documentos com campo `id` único."""

    def insert(self, document: Mapping[str, Any]) -> str:
        """Grava um documento novo; `id` ausente ou repetido é `StorageError`. Devolve o id."""

    def get(self, document_id: str) -> dict[str, Any] | None:
        """O documento com esse id, ou None."""

    def find(self, where: Mapping[str, Any]) -> list[dict[str, Any]]:
        """Documentos que casam com todos os campos de `where`, na ordem de inserção."""

    def upsert(self, document_id: str, changes: Mapping[str, Any]) -> None:
        """Mescla `changes` no documento, ou cria `{"id": document_id, **changes}`."""

    def delete(self, where: Mapping[str, Any]) -> int:
        """Apaga os documentos que casam com `where` e devolve quantos saíram."""


class Database(Protocol):
    """Conjunto de coleções identificadas por nome."""

    def collection(self, name: str) -> Collection:
        """A coleção `name`, criada sob demanda."""


class FileStore(Protocol):
    """Arquivos binários identificados por chave (`pasta/nome.ext`)."""

    def put(self, key: str, source: Path) -> int:
        """Copia `source` para `key` e devolve o tamanho gravado."""

    def read(self, key: str) -> bytes | None:
        """Conteúdo de `key`, ou None se não existir."""

    def delete(self, key: str) -> bool:
        """Apaga `key`; False se não existia."""

    def keys(self, prefix: str) -> list[str]:
        """Chaves que começam com `prefix`."""
