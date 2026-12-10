"""Pipeline de um arquivo: extrair para Markdown, quebrar em chunks e gravar no namespace temporário.

Cada etapa é anunciada antes de começar, para a tela acompanhar. O documento no vector store é
"{knowledge_base_id}.{file_id}": o mesmo arquivo em duas bases não sobrescreve o da outra.

Como testar, na raiz do repositório (sem custo, sem rede: FakeIndex + embedding falso):
    uv run python src/embedding/pipeline.py

Confere: as etapas na ordem, os metadados de cada chunk, o mesmo arquivo em duas bases, apagar e arquivo sem texto.
Esperado na última linha: "pipeline: ok".
"""

import hashlib
import logging
import sys
import threading
from collections.abc import Callable, Iterator
from io import BytesIO
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.embedding.config import FILE_ID_LENGTH, NAMESPACE  # noqa: E402
from src.embedding.errors import EmbeddingError, guarded  # noqa: E402
from src.embedding.text_split import MarkdownChunker  # noqa: E402
from src.extract.errors import ExtractionError  # noqa: E402
from src.extract.extractor import FileContentExtractor  # noqa: E402
from src.vector_store.pinecone.errors import (  # noqa: E402
    InvalidInputError,
    VectorStoreConfigError,
    VectorStoreError,
)
from src.vector_store.pinecone.index_manager import PineconeIndexManager  # noqa: E402
from src.vector_store.pinecone.pinecone_client import PineconeClient  # noqa: E402
from src.vector_store.pinecone.vector_store import VectorStore  # noqa: E402
from src.vector_store.pinecone.vector_store_manager import PineconeVectorStoreManager  # noqa: E402

logger = logging.getLogger("embedding.EmbeddingPipeline")


def open_pinecone_store(namespace: str = NAMESPACE) -> VectorStore:
    """VectorStore de um namespace no Pinecone real (padrão: o temporário)."""
    try:
        client = PineconeClient()
        return PineconeVectorStoreManager(client, PineconeIndexManager(client)).open(namespace)
    except Exception:
        logger.exception("failed to open the vector store (namespace %r)", namespace)
        raise


class EmbeddingPipeline:
    """Indexa e apaga arquivos de uma base de conhecimento.

    Parâmetros:
        open_store: devolve o VectorStore; chamado só no primeiro uso.
        chunker: quebra o Markdown (padrão: MarkdownChunker).
    """

    def __init__(self, open_store: Callable[[], VectorStore] = open_pinecone_store,
                 chunker: MarkdownChunker | None = None) -> None:
        """Guarda as dependências. Sem rede."""
        self._open_store = open_store
        self._chunker = chunker or MarkdownChunker()
        self._store: VectorStore | None = None
        self._lock = threading.Lock()

    @staticmethod
    @guarded
    def file_id(data: bytes) -> str:
        """Começo do SHA-256 do conteúdo: mesmo arquivo, mesmo id."""
        return hashlib.sha256(data).hexdigest()[:FILE_ID_LENGTH]

    def run(self, base_id: str, file_name: str, data: bytes) -> Iterator[tuple[str, int]]:
        """Indexa o arquivo. Produz (etapa, chunks): extracting, chunking, saving e processed."""
        stage = "extracting"
        try:
            extension = Path(file_name).suffix.lower().lstrip(".")
            file_id = self.file_id(data)
            yield stage, 0
            markdown = FileContentExtractor(BytesIO(data), extension).extract()["file_content"]
            stage = "chunking"
            yield stage, 0
            chunks = self._chunker.split(markdown)
            if not chunks:
                raise EmbeddingError("No text could be extracted from this file.", 422)
            stage = "saving"
            yield stage, len(chunks)
            result = self.store().write_document(self._document_id(base_id, file_id), chunks, {
                "knowledge_base_id": base_id,
                "file_id": file_id,
                "file_name": file_name,
                "file_extension": extension,
            })
            logger.info("%r indexed in base %s: %d chunks", file_name, base_id, result.written)
            yield "processed", result.written
        except Exception as error:
            logger.warning("%r failed while %s: %s", file_name, stage, type(error).__name__,
                           exc_info=logger.isEnabledFor(logging.DEBUG))
            raise self._explain(error) from error

    @guarded
    def delete(self, base_id: str, file_id: str) -> int:
        """Apaga os vetores do arquivo naquela base e devolve quantos eram."""
        return self.store().delete_document(self._document_id(base_id, file_id))

    def store(self) -> VectorStore:
        """VectorStore aberto uma vez e reaproveitado."""
        try:
            with self._lock:
                if self._store is None:
                    self._store = self._open_store()
                return self._store
        except Exception as error:
            logger.warning("vector store unavailable: %s", type(error).__name__)
            raise

    @staticmethod
    def _document_id(base_id: str, file_id: str) -> str:
        """Id do documento no vector store."""
        try:
            return f"{base_id}.{file_id}"
        except Exception:
            logger.exception("failed to build the document id")
            raise

    @staticmethod
    def _explain(error: Exception) -> EmbeddingError:
        """Traduz a falha de uma etapa para a mensagem da tela."""
        try:
            if isinstance(error, EmbeddingError):
                return error
            if isinstance(error, ExtractionError):
                return EmbeddingError("Could not read this file. It may be corrupted or protected.", 422)
            if isinstance(error, VectorStoreConfigError):
                return EmbeddingError("Vector store not configured. Check the Pinecone and OpenAI keys.", 500)
            if isinstance(error, InvalidInputError):
                return EmbeddingError("The vector store refused this file (too large?).", 422)
            if isinstance(error, VectorStoreError):
                return EmbeddingError("Vector store or embedding provider unavailable. Try again.", 502)
            return EmbeddingError("Unexpected error. Check the server log.", 500)
        except Exception:
            logger.exception("failed to explain the error")
            return EmbeddingError("Unexpected error. Check the server log.", 500)


if __name__ == "__main__":
    from langchain_core.embeddings import DeterministicFakeEmbedding

    from src.logging import LogManager
    from src.vector_store.pinecone.test.fakes import FakeIndex

    LogManager().setup()
    for name in ("embedding", "extract", "vector_store"):
        logging.getLogger(name).setLevel(logging.CRITICAL)

    fake = FakeIndex()
    pipeline = EmbeddingPipeline(
        lambda: VectorStore(fake, NAMESPACE, DeterministicFakeEmbedding(size=8), 8))
    sample = b"# Prazos de reembolso\n\nPix: 2 dias uteis.\n\n## Anexos\n"

    stages = [stage for stage, _ in pipeline.run("kb_one", "manual.txt", sample)]
    assert stages == ["extracting", "chunking", "saving", "processed"]
    file_id = pipeline.file_id(sample)
    record = pipeline.store().get_document(f"kb_one.{file_id}")[0]
    expected = {"knowledge_base_id": "kb_one", "file_id": file_id, "file_name": "manual.txt", "file_extension": "txt"}
    assert expected.items() <= record.metadata.items()
    assert set(record.metadata) == {*expected, "created_at", "updated_at"}
    texts = [item.text for item in pipeline.store().get_document(f"kb_one.{file_id}")]
    assert texts == ["# Prazos de reembolso\n\nPix: 2 dias uteis.\n\n## Anexos"], texts
    list(pipeline.run("kb_two", "manual.txt", sample))
    assert pipeline.delete("kb_one", file_id) > 0
    assert pipeline.store().get_document(f"kb_two.{file_id}")

    try:
        list(pipeline.run("kb_one", "empty.txt", b"   \n"))
    except EmbeddingError as error:
        assert error.status == 422
    else:
        raise AssertionError("a file without text should fail")
    print("pipeline: ok")
