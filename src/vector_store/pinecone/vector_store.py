"""Documentos dentro de um namespace do Pinecone: gravar (criar ou substituir), ler, atualizar metadados, apagar e buscar.

Cada chunk tem o id "{document_id}#{revisão}#{chunk:05d}" (revisão = milissegundos epoch, 13 dígitos). O prefixo
"{document_id}#" acha todos os vetores de um documento pelo list do Pinecone, sem consulta por vetor e sem teto de
10 mil. Gravar escreve a revisão nova inteira e só depois apaga a antiga: uma falha no meio deixa a versão anterior
valendo, e repetir a gravação sempre converge. O texto não é alterado no lugar: muda-se gravando de novo.

Como testar, na raiz do repositório (sem custo, sem rede: FakeIndex + DeterministicFakeEmbedding):
    uv run python src/vector_store/pinecone/vector_store.py

Confere: gravar e ler um documento (S1), substituir com menos chunks preservando created_at (S3), id doc1 não
pega doc10 (S4), atualizar metadados sem mexer no texto (S5), documento inexistente (S11), entradas recusadas antes
da rede (S12), busca com filtro de datas (S13), falha num lote com rollback (S14), rollback que também falha
(pending_cleanup) e repetição que converge (S17), falha ao apagar a versão antiga (S18), dimensão errada do modelo
e atualização interrompida no meio. Os erros esperados não aparecem no terminal (logs do módulo silenciados).
Esperado na última linha: "vector_store: ok".
"""

import itertools
import logging
import sys
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from pinecone.db_data import Index

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.logging import LogManager  # noqa: E402
from src.vector_store.pinecone.config import (  # noqa: E402
    CHUNK_INDEX_KEY,
    CREATED_AT_KEY,
    DELETE_BATCH_SIZE,
    DOCUMENT_ID_KEY,
    DOCUMENT_ID_MAX_LENGTH,
    EMBEDDING_BATCH_SIZE,
    FETCH_BATCH_SIZE,
    LIST_PAGE_SIZE,
    MAX_CHUNKS_PER_DOCUMENT,
    TEXT_KEY,
    TOP_K_MAX,
    UPDATED_AT_KEY,
    UPSERT_BATCH_SIZE,
    K,
)
from src.vector_store.pinecone.errors import (  # noqa: E402
    DocumentNotFoundError,
    InvalidInputError,
    VectorStoreConfigError,
    VectorStoreError,
    VectorStoreUnavailableError,
    guarded,
)
from src.vector_store.pinecone.metadata import MetadataCodec  # noqa: E402
from src.vector_store.pinecone.pinecone_client import sdk_call  # noqa: E402
from src.vector_store.pinecone.records import VectorRecord, WriteResult  # noqa: E402

ID_SEPARATOR = "#"
_ALLOWED_ID_CHARS = frozenset(chr(code) for code in range(32, 127)) - {ID_SEPARATOR}

logger = logging.getLogger("vector_store.VectorStore")


def utc_now() -> datetime:
    """Agora, em UTC: o relógio padrão do VectorStore."""
    return datetime.now(UTC)


class VectorStore:
    """Documentos de um namespace: cada documento é um conjunto de chunks com o mesmo prefixo de id.

    Parâmetros:
        index: handle do índice do SDK (nos testes, um FakeIndex com os mesmos métodos).
        namespace: namespace de todas as chamadas.
        embedding: modelo que gera os vetores dos chunks e da consulta.
        dimension: dimensão do índice; vetor de outro tamanho é recusado antes de gravar.
        now: relógio (padrão: utc_now); define as datas e a revisão, e os testes o fixam.
    """

    def __init__(self, index: Index, namespace: str, embedding: Embeddings, dimension: int,
                 now: Callable[[], datetime] = utc_now) -> None:
        """Guarda as dependências. Sem rede."""
        self._index = index
        self.namespace = namespace
        self._embedding = embedding
        self._dimension = dimension
        self._codec = MetadataCodec()
        self._now = now

    @guarded()
    def write_document(self, document_id: str, chunks: Sequence[Document],
                       metadata: Mapping[str, Any] | None = None) -> WriteResult:
        """Cria ou substitui o documento: grava a revisão nova inteira e depois apaga as anteriores.

        Parâmetros:
            document_id: identidade estável do documento (ex.: id do arquivo); ASCII imprimível, sem "#".
            chunks: os pedaços, na ordem; page_content é o texto vetorizado e gravado, metadata vai junto.
            metadata: metadados do documento inteiro, repetidos em cada chunk (o do chunk vence em chave igual).
        """
        self._check_document_id(document_id)
        if not chunks:
            raise InvalidInputError(f"document {document_id!r} has no chunks")
        if len(chunks) > MAX_CHUNKS_PER_DOCUMENT:
            raise InvalidInputError(f"document {document_id!r} has {len(chunks)} chunks; the limit is "
                                    f"{MAX_CHUNKS_PER_DOCUMENT}")
        for position, chunk in enumerate(chunks):
            if not isinstance(chunk.page_content, str) or not chunk.page_content.strip():
                raise InvalidInputError(f"document {document_id!r}: chunk {position} has empty text")
        now = self._now()
        updated_at = self._codec.to_epoch(now)
        revision = f"{int(now.timestamp() * 1000):013d}"
        records = self._build_records(document_id, revision, chunks, metadata or {}, now)

        old_ids = self._list_ids(document_id)
        created_at = self._original_created_at(old_ids)
        if created_at is None:
            created_at = updated_at

        written: list[str] = []
        try:
            self._upsert_batches(records, created_at, written)
        except Exception as error:
            leftover = self._rollback(written)
            if leftover:
                raise VectorStoreUnavailableError(
                    f"write of {document_id!r} failed and {len(leftover)} vectors of the partial revision could not "
                    f"be removed; repeat the write to clean them ({type(error).__name__})",
                    pending_cleanup=leftover,
                ) from error
            raise

        written_set = set(written)
        stale = [vector_id for vector_id in old_ids if vector_id not in written_set]
        try:
            self._delete_ids(stale)
        except VectorStoreError as error:
            raise VectorStoreUnavailableError(
                f"new revision of {document_id!r} written, but {len(stale)} old vectors could not be deleted; "
                f"repeat the write to clean them",
                pending_cleanup=stale,
            ) from error

        logger.info("document %r written to %r: %d vectors, %d old removed",
                    document_id, self.namespace, len(written), len(stale))
        return WriteResult(document_id=document_id, namespace=self.namespace, written=len(written),
                           removed=len(stale), created_at=self._codec.from_epoch(created_at),
                           updated_at=self._codec.from_epoch(updated_at))

    @guarded()
    def delete_document(self, document_id: str) -> int:
        """Apaga todos os vetores do documento e devolve quantos eram (0 quando não havia)."""
        self._check_document_id(document_id)
        ids = self._list_ids(document_id)
        self._delete_ids(ids)
        logger.info("document %r deleted from %r: %d vectors", document_id, self.namespace, len(ids))
        return len(ids)

    @guarded()
    def update_metadata(self, document_id: str, changes: Mapping[str, Any]) -> int:
        """Muda metadados em todos os vetores do documento, sem tocar no texto; devolve quantos vetores mudaram.

        Parâmetros:
            document_id: documento a atualizar.
            changes: chaves a gravar (as outras ficam como estão); chaves reservadas são recusadas.
        """
        self._check_document_id(document_id)
        if not changes:
            raise InvalidInputError("no metadata changes given")
        encoded = self._codec.encode(changes)
        encoded[UPDATED_AT_KEY] = self._codec.to_epoch(self._now())
        ids = self._list_ids(document_id)
        if not ids:
            raise DocumentNotFoundError(f"document {document_id!r} not found in namespace {self.namespace!r}")
        for done, vector_id in enumerate(ids):
            try:
                sdk_call(lambda vector_id=vector_id: self._index.update(id=vector_id, set_metadata=encoded,
                                                                        namespace=self.namespace),
                         f"update metadata of {vector_id!r}")
            except VectorStoreError as error:
                raise type(error)(f"metadata update of {document_id!r} stopped after {done} of {len(ids)} vectors; "
                                  f"repeat it to finish: {error}") from error
        logger.info("document %r in %r: metadata keys %s updated on %d vectors",
                    document_id, self.namespace, sorted(changes), len(ids))
        return len(ids)

    @guarded()
    def get_document(self, document_id: str) -> list[VectorRecord]:
        """Chunks da revisão mais nova do documento, em ordem (lista vazia se ele não existe)."""
        self._check_document_id(document_id)
        ids = self._latest_revision(self._list_ids(document_id))
        records = []
        for batch in itertools.batched(ids, FETCH_BATCH_SIZE):
            response = sdk_call(lambda batch=batch: self._index.fetch(ids=list(batch), namespace=self.namespace),
                                f"fetch {len(batch)} vectors of {document_id!r}")
            for vector_id, vector in (response.vectors or {}).items():
                records.append(self._to_record(vector_id, vector.metadata or {}, None))
        records.sort(key=lambda record: (record.chunk_index is None, record.chunk_index or 0, record.id))
        return records

    @guarded()
    def search(self, query: str, k: int = K, filter: Mapping[str, Any] | None = None) -> list[VectorRecord]:
        """Os k chunks mais parecidos com query, filtrados por metadados (datetime vale nos filtros).

        Parâmetros:
            query: texto da consulta.
            k: quantos resultados (1 a TOP_K_MAX).
            filter: filtro do Pinecone; MetadataCodec.date_range monta intervalos de datas.
        """
        if not isinstance(query, str) or not query.strip():
            raise InvalidInputError("search query is empty")
        if not isinstance(k, int) or isinstance(k, bool) or not 1 <= k <= TOP_K_MAX:
            raise InvalidInputError(f"k must be between 1 and {TOP_K_MAX}, got {k!r}")
        encoded_filter = self._codec.encode_filter(filter) if filter else None
        try:
            vector = self._embedding.embed_query(query)
        except Exception as error:
            raise VectorStoreUnavailableError(f"embedding provider failed for the query "
                                              f"({type(error).__name__})") from error
        self._check_dimension([vector])
        response = sdk_call(lambda: self._index.query(vector=list(vector), top_k=k, namespace=self.namespace,
                                                      filter=encoded_filter, include_metadata=True),
                            f"search in {self.namespace!r}")
        return [self._to_record(match.id, match.metadata or {}, match.score) for match in response.matches or []]

    def _build_records(self, document_id: str, revision: str, chunks: Sequence[Document],
                       metadata: Mapping[str, Any], now: datetime) -> list[dict[str, Any]]:
        """Ids e metadados finais de cada chunk, validados (tipos e 40 KB) antes de qualquer chamada paga."""
        base = self._codec.encode(metadata)
        stamp = self._codec.to_epoch(now)
        records = []
        for position, chunk in enumerate(chunks):
            try:
                own = self._codec.encode(chunk.metadata or {})
                combined = {**base, **own, TEXT_KEY: chunk.page_content, DOCUMENT_ID_KEY: document_id,
                            CHUNK_INDEX_KEY: position, CREATED_AT_KEY: stamp, UPDATED_AT_KEY: stamp}
                self._codec.ensure_size(combined)
            except InvalidInputError as error:
                raise InvalidInputError(f"document {document_id!r}, chunk {position}: {error}") from error
            records.append({"id": self._chunk_id(document_id, revision, position), "metadata": combined})
        return records

    def _list_ids(self, document_id: str) -> list[str]:
        """Todos os ids com o prefixo do documento, de todas as revisões, página por página."""
        prefix = f"{document_id}{ID_SEPARATOR}"
        ids: list[str] = []
        token: str | None = None
        while True:
            page = sdk_call(lambda token=token: self._index.list_paginated(prefix=prefix, limit=LIST_PAGE_SIZE,
                                                                          pagination_token=token,
                                                                          namespace=self.namespace),
                            f"list vectors of {document_id!r}")
            ids.extend(vector.id for vector in page.vectors or [])
            token = page.pagination.next if page.pagination else None
            if not token:
                return ids

    def _original_created_at(self, ids: list[str]) -> int | None:
        """created_at da revisão mais nova já gravada (None para documento novo ou created_at legado em texto)."""
        latest = self._latest_revision(ids)
        if not latest:
            return None
        response = sdk_call(lambda: self._index.fetch(ids=[latest[0]], namespace=self.namespace),
                            f"fetch {latest[0]!r}")
        vector = (response.vectors or {}).get(latest[0])
        value = (vector.metadata or {}).get(CREATED_AT_KEY) if vector is not None else None
        if isinstance(value, int | float) and not isinstance(value, bool):
            return int(value)
        return None

    def _upsert_batches(self, records: list[dict[str, Any]], created_at: int, written: list[str]) -> None:
        """Vetoriza e grava em lotes; os ids de cada lote entram em written antes do upsert, para o rollback
        cobrir também um lote gravado só em parte."""
        for batch in itertools.batched(records, EMBEDDING_BATCH_SIZE):
            texts = [record["metadata"][TEXT_KEY] for record in batch]
            try:
                vectors = self._embedding.embed_documents(texts)
            except Exception as error:
                raise VectorStoreUnavailableError(f"embedding provider failed for {len(texts)} chunks "
                                                  f"({type(error).__name__})") from error
            if len(vectors) != len(batch):
                raise VectorStoreUnavailableError(f"embedding provider returned {len(vectors)} vectors "
                                                  f"for {len(batch)} chunks")
            self._check_dimension(vectors)
            payload = [{"id": record["id"], "values": list(values),
                        "metadata": {**record["metadata"], CREATED_AT_KEY: created_at}}
                       for record, values in zip(batch, vectors, strict=True)]
            written.extend(record["id"] for record in batch)
            sdk_call(lambda payload=payload: self._index.upsert(vectors=payload, namespace=self.namespace,
                                                                batch_size=UPSERT_BATCH_SIZE, show_progress=False),
                     f"upsert {len(payload)} vectors into {self.namespace!r}")

    def _rollback(self, ids: list[str]) -> list[str]:
        """Tenta apagar a revisão parcial; devolve os ids que ficaram (vazio = desfeito)."""
        if not ids:
            return []
        try:
            self._delete_ids(ids)
        except VectorStoreError as error:
            logger.warning("rollback failed in %r: %d vectors of a partial revision left (%s)",
                           self.namespace, len(ids), type(error).__name__)
            return list(ids)
        logger.info("rollback in %r: %d vectors of the partial revision removed", self.namespace, len(ids))
        return []

    def _delete_ids(self, ids: list[str]) -> None:
        """Apaga ids em lotes de DELETE_BATCH_SIZE."""
        for batch in itertools.batched(ids, DELETE_BATCH_SIZE):
            sdk_call(lambda batch=batch: self._index.delete(ids=list(batch), namespace=self.namespace),
                     f"delete {len(batch)} vectors from {self.namespace!r}")

    def _latest_revision(self, ids: list[str]) -> list[str]:
        """Ids da maior revisão (segundo campo do id), ordenados; avisa quando havia mais de uma."""
        revisions: dict[str, list[str]] = {}
        for vector_id in ids:
            parts = vector_id.split(ID_SEPARATOR)
            if len(parts) == 3:
                revisions.setdefault(parts[1], []).append(vector_id)
        if not revisions:
            return []
        if len(revisions) > 1:
            logger.warning("%d revisions found for %r in %r; using the newest (repeat the write to clean up)",
                           len(revisions), ids[0].split(ID_SEPARATOR)[0], self.namespace)
        return sorted(revisions[max(revisions)])

    def _check_dimension(self, vectors: Sequence[Sequence[float]]) -> None:
        """Recusa vetores com tamanho diferente da dimensão do índice."""
        for vector in vectors:
            if len(vector) != self._dimension:
                raise VectorStoreConfigError(f"embedding model returned {len(vector)} dimensions but the index has "
                                             f"{self._dimension}")

    def _to_record(self, vector_id: str, metadata: Mapping[str, Any], score: float | None) -> VectorRecord:
        """VectorRecord a partir do que o Pinecone devolve; campos próprios ficam None em vetores legados."""
        decoded = self._codec.decode(metadata)
        text = decoded.pop(TEXT_KEY, "")
        document_id = decoded.pop(DOCUMENT_ID_KEY, None)
        chunk_index = decoded.pop(CHUNK_INDEX_KEY, None)
        return VectorRecord(id=vector_id, text=text if isinstance(text, str) else str(text), score=score,
                            document_id=document_id if isinstance(document_id, str) else None,
                            chunk_index=chunk_index if isinstance(chunk_index, int) else None, metadata=decoded)

    @staticmethod
    def _check_document_id(document_id: str) -> str:
        """Devolve o id se for ASCII imprimível, sem "#", não vazio e até DOCUMENT_ID_MAX_LENGTH."""
        if not isinstance(document_id, str) or not document_id.strip():
            raise InvalidInputError("document_id must be a non-empty string")
        if len(document_id) > DOCUMENT_ID_MAX_LENGTH:
            raise InvalidInputError(f"document_id has {len(document_id)} characters; the limit is "
                                    f"{DOCUMENT_ID_MAX_LENGTH}")
        if not set(document_id) <= _ALLOWED_ID_CHARS:
            raise InvalidInputError(f"document_id {document_id!r} must be printable ASCII without '#'")
        return document_id

    @staticmethod
    def _chunk_id(document_id: str, revision: str, index: int) -> str:
        """Id do vetor: "{document_id}#{revisão}#{chunk:05d}"."""
        return f"{document_id}{ID_SEPARATOR}{revision}{ID_SEPARATOR}{index:05d}"


if __name__ == "__main__":
    from datetime import timedelta

    from langchain_core.embeddings import DeterministicFakeEmbedding

    from src.vector_store.pinecone.test.fakes import FakeIndex

    LogManager().setup()
    logging.getLogger("vector_store").setLevel(logging.CRITICAL)

    class Clock:
        """Relógio controlado: avança 1 minuto a cada leitura."""

        def __init__(self) -> None:
            """Começa em 2026-12-09 12:00 UTC."""
            self.current = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)

        def __call__(self) -> datetime:
            """Devolve a hora atual e avança."""
            self.current += timedelta(minutes=1)
            return self.current

    def make(dimension: int = 8, model_dimension: int = 8) -> tuple[VectorStore, FakeIndex]:
        """VectorStore sobre um FakeIndex vazio, com páginas pequenas para exercitar a paginação."""
        fake = FakeIndex(page_size_cap=3)
        return VectorStore(fake, "ns", DeterministicFakeEmbedding(size=model_dimension), dimension, Clock()), fake

    def chunks(*texts: str) -> list[Document]:
        """Chunks com um título h1 em cada um."""
        return [Document(page_content=text, metadata={"h1": "Manual"}) for text in texts]

    def expect(error_type: type[BaseException], call: Callable[[], Any]) -> BaseException:
        """Roda call e confere que ele levanta error_type."""
        try:
            call()
        except error_type as error:
            return error
        raise AssertionError(f"expected {error_type.__name__}")

    published = datetime(2026, 11, 1, 9, 0, tzinfo=UTC)
    texts = [f"Seção {n}: o reembolso por Pix sai em {n} dias úteis." for n in range(7)]

    store, fake = make()
    first = store.write_document("manual", chunks(*texts), {"file_name": "manual.md", "published_at": published})
    assert (first.written, first.removed) == (7, 0)
    got = store.get_document("manual")
    assert [record.text for record in got] == texts
    assert [record.chunk_index for record in got] == list(range(7))
    assert got[0].metadata["published_at"] == published and got[0].metadata["h1"] == "Manual"
    assert got[0].metadata["created_at"] == first.created_at == first.updated_at
    assert got[0].document_id == "manual" and got[0].score is None
    print("S1 write and read: ok")

    second = store.write_document("manual", chunks(*texts[:3]), {"file_name": "manual.md"})
    assert (second.written, second.removed) == (3, 7)
    assert second.created_at == first.created_at and second.updated_at > first.updated_at
    again = store.get_document("manual")
    assert [record.text for record in again] == texts[:3]
    assert again[0].metadata["created_at"] == first.created_at and "published_at" not in again[0].metadata
    assert len(fake.data["ns"]) == 3
    print("S3 replace with fewer chunks, created_at kept: ok")

    store.write_document("manual10", chunks("outro documento"))
    assert store.delete_document("manual") == 3
    assert store.get_document("manual") == [] and len(store.get_document("manual10")) == 1
    assert store.delete_document("manual") == 0
    print("S4 prefix isolation and delete: ok")

    store.write_document("faq", chunks("Pergunta 1", "Pergunta 2"))
    before = store.get_document("faq")
    reviewed = datetime(2026, 12, 10, 8, 0, tzinfo=UTC)
    assert store.update_metadata("faq", {"status": "aprovado", "reviewed_at": reviewed}) == 2
    after = store.get_document("faq")
    assert [record.text for record in after] == [record.text for record in before]
    assert after[0].metadata["status"] == "aprovado" and after[0].metadata["reviewed_at"] == reviewed
    assert after[0].metadata["updated_at"] > before[0].metadata["updated_at"]
    assert after[0].metadata["created_at"] == before[0].metadata["created_at"]
    print("S5 metadata update keeps text: ok")

    expect(DocumentNotFoundError, lambda: store.update_metadata("missing", {"status": "x"}))
    print("S11 missing document: ok")

    calls_before = dict(fake.calls)
    invalid_calls = [
        lambda: store.write_document("a#b", chunks("x")),
        lambda: store.write_document("", chunks("x")),
        lambda: store.write_document("ç", chunks("x")),
        lambda: store.write_document("x" * 401, chunks("x")),
        lambda: store.write_document("doc", []),
        lambda: store.write_document("doc", chunks("ok", "   ")),
        lambda: store.write_document("doc", chunks("x"), {"owner": None}),
        lambda: store.write_document("doc", chunks("x"), {"text": "x"}),
        lambda: store.write_document("doc", chunks("x"), {"seen_at": datetime(2026, 1, 1)}),
        lambda: store.write_document("doc", chunks("x" * 41_000)),
        lambda: store.update_metadata("faq", {}),
        lambda: store.update_metadata("faq", {"created_at": reviewed}),
        lambda: store.search("   "),
        lambda: store.search("pix", k=0),
        lambda: store.search("pix", k=TOP_K_MAX + 1),
        lambda: store.search("pix", filter={"x_at": {"$gte": datetime(2026, 1, 1)}}),
    ]
    for invalid in invalid_calls:
        expect(InvalidInputError, invalid)
    assert fake.calls == calls_before, "invalid input must not reach the index"
    print("S12 invalid input rejected before the network: ok")

    store, fake = make()
    store.write_document("old", chunks("Prazo do reembolso por Pix"), {"category": "pix"})
    store.write_document("new", chunks("Horário da loja aos sábados"), {"category": "loja"})
    store.write_document("new2", chunks("Prazo do reembolso por Pix"), {"category": "pix"})
    hits = store.search("Prazo do reembolso por Pix", k=2)
    assert hits[0].score is not None and hits[0].score > 0.99 and hits[0].document_id in {"old", "new2"}
    cutoff = store.get_document("new")[0].metadata["created_at"]
    recent = store.search("Prazo do reembolso por Pix", k=10,
                          filter={"$and": [{"category": {"$eq": "pix"}},
                                           MetadataCodec.date_range("created_at", start=cutoff)]})
    assert [hit.document_id for hit in recent] == ["new2"]
    print("S13 search with date filter: ok")

    store, fake = make()
    store.write_document("big", chunks(*texts))
    original = store.get_document("big")
    fake.fail_on("upsert", 1)
    expect(VectorStoreUnavailableError, lambda: store.write_document("big", chunks("novo texto")))
    assert [record.text for record in store.get_document("big")] == [record.text for record in original]
    assert len(fake.data["ns"]) == 7
    print("S14 failed batch rolled back, previous version intact: ok")

    fake.fail_on("upsert", 1)
    fake.fail_on("delete", 1)
    error = expect(VectorStoreUnavailableError, lambda: store.write_document("big", chunks("novo texto")))
    assert len(error.pending_cleanup) == 1 and error.pending_cleanup[0].startswith("big#")
    result = store.write_document("big", chunks("novo texto"))
    assert result.removed == 7 and len(fake.data["ns"]) == 1
    assert [record.text for record in store.get_document("big")] == ["novo texto"]
    print("S17 rollback failure leaves pending_cleanup; retry converges: ok")

    fake.fail_on("delete", 1)
    error = expect(VectorStoreUnavailableError, lambda: store.write_document("big", chunks("A", "B")))
    assert len(error.pending_cleanup) == 1
    assert [record.text for record in store.get_document("big")] == ["A", "B"]
    store.write_document("big", chunks("A", "B"))
    assert len(fake.data["ns"]) == 2
    print("S18 failure deleting the old version; retry converges: ok")

    store, fake = make(dimension=8, model_dimension=4)
    expect(VectorStoreConfigError, lambda: store.write_document("doc", chunks("x")))
    assert fake.data.get("ns", {}) == {}
    print("wrong model dimension rejected before writing: ok")

    store, fake = make()
    store.write_document("faq", chunks("1", "2", "3", "4"))
    fake.fail_on("update", 3)
    error = expect(VectorStoreUnavailableError, lambda: store.update_metadata("faq", {"status": "x"}))
    assert "after 2 of 4" in str(error)
    assert store.update_metadata("faq", {"status": "x"}) == 4
    print("update stopped midway reports progress; retry finishes: ok")

    print("vector_store: ok")
