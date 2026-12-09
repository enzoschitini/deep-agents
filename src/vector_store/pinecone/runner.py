"""Autoteste do vector store no Pinecone real: monta as peças como um consumidor faria e roda o fluxo inteiro.

Como testar, na raiz do repositório:
    uv run python src/vector_store/pinecone/runner.py           (só leitura: índices e namespaces)
    uv run python src/vector_store/pinecone/runner.py --write   (fluxo inteiro num namespace temporário)

Com --write: abre "selftest-<hora>" no índice padrão, quebra um manual de exemplo com MarkdownChunker, grava,
espera ficar visível, confere a ida e volta das datas, atualiza metadados, busca com filtro de status e de datas,
regrava com menos chunks conferindo que created_at foi preservado, apaga o documento e, no fim (mesmo com falha),
apaga o namespace. O Pinecone serverless demora alguns segundos para refletir escritas; cada passo espera até 60 s.
Esperado na última linha: "runner: ok". Precisa de PINECONE_API_KEY e, no --write, OPENAI_API_KEY (embedding de
uns 10 textos curtos, uma fração de centavo).
"""

import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.embedding.text_split import MarkdownChunker  # noqa: E402
from src.logging import LogManager  # noqa: E402
from src.vector_store.pinecone.index_manager import PineconeIndexManager  # noqa: E402
from src.vector_store.pinecone.metadata import MetadataCodec  # noqa: E402
from src.vector_store.pinecone.pinecone_client import PineconeClient  # noqa: E402
from src.vector_store.pinecone.vector_store_manager import PineconeVectorStoreManager  # noqa: E402

WAIT_TIMEOUT_S = 60.0
WAIT_STEP_S = 2.0
DOCUMENT_ID = "manual-selftest"
SAMPLE_MARKDOWN = """\
# Manual de atendimento

## Reembolso

O reembolso por Pix sai em até 2 dias úteis depois da aprovação do pedido.
No cartão de crédito, o estorno aparece em até duas faturas.

## Horário da loja

A loja abre de segunda a sexta das 9h às 18h e aos sábados das 8h às 12h.

## Trocas

Trocas são aceitas em até 30 dias com a nota fiscal e o produto sem uso.
"""


def _wait_until(condition: Callable[[], bool], what: str) -> None:
    """Repete condition até valer ou WAIT_TIMEOUT_S acabar (o serverless demora a refletir escritas)."""
    deadline = time.monotonic() + WAIT_TIMEOUT_S
    while time.monotonic() < deadline:
        if condition():
            return
        time.sleep(WAIT_STEP_S)
    raise AssertionError(f"timed out waiting for: {what}")


def run_selftest(write: bool = False) -> None:
    """Lista índices e namespaces; com write, roda gravar, ler, atualizar, buscar, regravar e apagar de verdade."""
    client = PineconeClient()
    indexes = PineconeIndexManager(client)
    stores = PineconeVectorStoreManager(client, indexes)

    for name in indexes.list_indexes():
        info = indexes.describe_index(name)
        print(f"index {name}: dimension={info.dimension} serverless={info.serverless} ready={info.ready}")
    print(f"namespaces of {client.index_name!r}:")
    for name, count in stores.list_namespaces().items():
        print(f"  {name or '(empty)'}: {count}")
    if not write:
        return

    namespace = f"selftest-{datetime.now(UTC):%Y%m%d-%H%M%S}"
    store = stores.open(namespace)
    try:
        chunks = MarkdownChunker(chunk_size=100, chunk_overlap=0).split(SAMPLE_MARKDOWN)
        published = datetime(2026, 11, 1, 9, 30, tzinfo=UTC)
        first = store.write_document(DOCUMENT_ID, chunks, {"file_name": "manual.md", "published_at": published})
        print(f"written {first.written} chunks to {namespace!r}")
        _wait_until(lambda: len(store.get_document(DOCUMENT_ID)) == first.written, "first write visible")
        records = store.get_document(DOCUMENT_ID)
        assert [record.chunk_index for record in records] == list(range(first.written))
        assert records[0].metadata["published_at"] == published
        assert records[0].metadata["created_at"] == first.created_at
        print("dates round trip: ok")

        reviewed = datetime.now(UTC).replace(microsecond=0)
        assert store.update_metadata(DOCUMENT_ID, {"status": "aprovado", "reviewed_at": reviewed}) == first.written
        _wait_until(lambda: all(record.metadata.get("status") == "aprovado"
                                for record in store.get_document(DOCUMENT_ID)), "metadata update visible")
        assert store.get_document(DOCUMENT_ID)[0].metadata["reviewed_at"] == reviewed
        print("metadata update: ok")

        window = MetadataCodec.date_range("created_at", start=first.created_at - timedelta(minutes=1))
        hits: list = []

        def search() -> bool:
            """Busca o prazo do reembolso entre os chunks aprovados criados há pouco."""
            hits[:] = store.search("Em quantos dias sai o reembolso por Pix?", k=2,
                                   filter={"$and": [{"status": {"$eq": "aprovado"}}, window]})
            return bool(hits)

        _wait_until(search, "search results")
        assert hits[0].document_id == DOCUMENT_ID and "Pix" in hits[0].text
        future = MetadataCodec.date_range("created_at", start=datetime.now(UTC) + timedelta(days=1))
        assert store.search("reembolso", k=2, filter=future) == []
        print(f"search with date filter: ok (score {hits[0].score:.3f})")

        second = store.write_document(DOCUMENT_ID, chunks[:2], {"file_name": "manual.md"})
        assert second.created_at == first.created_at and second.removed == first.written
        _wait_until(lambda: len(store.get_document(DOCUMENT_ID)) == 2, "rewrite visible")
        print("rewrite with fewer chunks, created_at kept: ok")

        _wait_until(lambda: store.delete_document(DOCUMENT_ID) >= 0 and not store.get_document(DOCUMENT_ID),
                    "document deleted")
        print("delete: ok")
    finally:
        stores.delete_namespace(namespace)
        print(f"namespace {namespace!r} cleaned up")


if __name__ == "__main__":
    LogManager().setup()
    run_selftest(write="--write" in sys.argv[1:])
    print("runner: ok")
