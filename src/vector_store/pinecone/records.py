"""Tipos que saem do módulo: descrição de índice, vetor lido e resultado de uma gravação. Sem Pinecone nem LangChain."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class IndexInfo:
    """O que o módulo precisa saber de um índice.

    Parâmetros:
        name: nome do índice; dimension: tamanho dos vetores; metric: métrica de similaridade;
        ready: se já aceita leitura e escrita; serverless: se é serverless (list por prefixo só existe nele);
        deletion_protection: se a proteção contra exclusão está ligada.
    """

    name: str
    dimension: int
    metric: str
    ready: bool
    serverless: bool
    deletion_protection: bool


@dataclass(frozen=True, slots=True)
class VectorRecord:
    """Um chunk lido do índice.

    Parâmetros:
        id: id do vetor; text: texto do chunk; score: similaridade na busca (None em get_document);
        document_id e chunk_index: None em vetores legados; metadata: demais metadados, datas como datetime UTC.
    """

    id: str
    text: str
    score: float | None
    document_id: str | None
    chunk_index: int | None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class WriteResult:
    """Resultado de write_document.

    Parâmetros:
        document_id: documento gravado; namespace: onde; written: vetores gravados; removed: vetores antigos
        apagados (0 = documento novo); created_at: criação original preservada; updated_at: momento desta gravação.
    """

    document_id: str
    namespace: str
    written: int
    removed: int
    created_at: datetime
    updated_at: datetime
