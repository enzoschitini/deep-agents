"""Vector stores dentro de um índice do Pinecone: um por namespace, mais listar e apagar namespaces.

Como testar, na raiz do repositório:
    uv run python src/vector_store/pinecone/vector_store.py           (só leitura)
    uv run python src/vector_store/pinecone/vector_store.py --write   (grava e apaga um namespace temporário)

Confere: regras de nome de namespace, a escolha do namespace padrão e lista os namespaces do índice padrão com o
total de vetores. Com --write grava 2 textos no namespace "selftest-<hora>" do índice padrão, encontra o certo
pela busca e apaga o namespace. Esperado na última linha: "vector_store: ok". Precisa de PINECONE_API_KEY e, no
--write, OPENAI_API_KEY (custo de embedding de 3 textos curtos, uma fração de centavo).
"""

import logging
import os
import sys
import time
from pathlib import Path

from langchain_core.embeddings import Embeddings
from langchain_openai import OpenAIEmbeddings
from langchain_pinecone import PineconeVectorStore

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.logging import LogManager  # noqa: E402
from src.vector_store.pinecone.config import (  # noqa: E402
    DIMENSIONS,
    EMBEDDING_BATCH_SIZE,
    EMBEDDING_MODEL,
    EMBEDDING_MODEL_ENV,
    NAMESPACE,
    NAMESPACE_ENV,
    NAMESPACE_MAX_LENGTH,
    TEXT_KEY,
)
from src.vector_store.pinecone.pinecone_client import PineconeClient  # noqa: E402

logger = logging.getLogger("vector_store.PineconeVectorStoreManager")


class PineconeVectorStoreManager:
    """Cria vector stores do LangChain sobre um índice, um por namespace, e cuida dos namespaces.

    Parâmetros:
        client: PineconeClient já configurado (a conexão e o índice padrão vêm dele).
        embedding: modelo de embedding; sem ele, usa OpenAIEmbeddings com o modelo e as dimensões do config.
        default_namespace: namespace padrão; sem ele, lê PINECONE_NAMESPACE ou usa o NAMESPACE do config.
    """

    def __init__(
        self,
        client: PineconeClient,
        embedding: Embeddings | None = None,
        default_namespace: str | None = None,
    ) -> None:
        """Guarda o cliente, o embedding e o namespace padrão."""
        try:
            self.client = client
            self._embedding = embedding
            self.default_namespace = self.validate_namespace(
                default_namespace or os.getenv(NAMESPACE_ENV) or NAMESPACE
            )
        except Exception:
            logger.exception("failed to build the vector store manager")
            raise

    @staticmethod
    def validate_namespace(namespace: str) -> str:
        """Devolve o namespace se não for vazio nem passar do limite do Pinecone; senão, ValueError."""
        try:
            if not namespace or not namespace.strip() or len(namespace) > NAMESPACE_MAX_LENGTH:
                raise ValueError(
                    f"invalid namespace {namespace!r}: it must not be empty nor longer than "
                    f"{NAMESPACE_MAX_LENGTH} characters"
                )
            return namespace
        except Exception:
            logger.exception("namespace rejected: %r", namespace)
            raise

    @property
    def embedding(self) -> Embeddings:
        """Modelo de embedding, criado no primeiro uso."""
        try:
            if self._embedding is None:
                model = os.getenv(EMBEDDING_MODEL_ENV) or EMBEDDING_MODEL
                self._embedding = OpenAIEmbeddings(model=model, dimensions=DIMENSIONS, chunk_size=EMBEDDING_BATCH_SIZE)
                logger.info("embedding model %r created", model)
            return self._embedding
        except Exception:
            logger.exception("failed to create the embedding model")
            raise

    def resolve_namespace(self, namespace: str | None = None) -> str:
        """O namespace pedido ou, sem ele, o padrão."""
        try:
            return self.validate_namespace(namespace) if namespace else self.default_namespace
        except Exception:
            logger.exception("failed to resolve the namespace %r", namespace)
            raise

    def vector_store(self, namespace: str | None = None, index_name: str | None = None) -> PineconeVectorStore:
        """Vector store do LangChain apontando para o namespace dentro do índice (o padrão, se nenhum for dado)."""
        resolved = self.resolve_namespace(namespace)
        try:
            store = PineconeVectorStore(
                index=self.client.index(index_name),
                embedding=self.embedding,
                text_key=TEXT_KEY,
                namespace=resolved,
            )
            logger.info("vector store ready (index=%r, namespace=%r)", index_name or self.client.index_name, resolved)
            return store
        except Exception:
            logger.exception("failed to create the vector store for namespace %r", resolved)
            raise

    def list_namespaces(self, index_name: str | None = None) -> dict[str, int]:
        """Namespaces do índice com o total de vetores de cada um."""
        try:
            stats = self.client.index(index_name).describe_index_stats()
            return {name: info.vector_count for name, info in (stats.namespaces or {}).items()}
        except Exception:
            logger.exception("failed to list the namespaces of %r", index_name or self.client.index_name)
            raise

    def delete_namespace(self, namespace: str, index_name: str | None = None) -> bool:
        """Apaga o namespace e todos os vetores dele; devolve False se ele não existia."""
        try:
            self.validate_namespace(namespace)
            if namespace not in self.list_namespaces(index_name):
                logger.info("namespace %r does not exist, nothing deleted", namespace)
                return False
            self.client.index(index_name).delete_namespace(namespace=namespace)
            logger.info("namespace %r deleted", namespace)
            return True
        except Exception:
            logger.exception("failed to delete the namespace %r", namespace)
            raise


def _wait_until(condition, timeout_s: float = 60.0) -> bool:
    """Repete a condição até ela valer ou o tempo acabar (o Pinecone serverless demora a refletir escritas)."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(2)
    return False


if __name__ == "__main__":
    LogManager().setup()

    for bad_namespace in ("", "   ", "n" * (NAMESPACE_MAX_LENGTH + 1)):
        try:
            PineconeVectorStoreManager.validate_namespace(bad_namespace)
            raise AssertionError(f"{bad_namespace[:10]!r} should be rejected")
        except ValueError:
            pass

    manager = PineconeVectorStoreManager(PineconeClient())
    assert manager.resolve_namespace() == manager.default_namespace
    assert manager.resolve_namespace("outro") == "outro"

    print(f"index  : {manager.client.index_name}")
    for name, count in manager.list_namespaces().items():
        print(f"  {name or '(empty)'}: {count}")

    if "--write" in sys.argv:
        temp_namespace = f"selftest-{time.strftime('%Y%m%d-%H%M%S')}"
        store = manager.vector_store(temp_namespace)
        store.add_texts(
            ["O reembolso por Pix sai em 2 dias úteis.", "A loja abre aos sábados das 8h às 12h."],
            metadatas=[{"topic": "reembolso"}, {"topic": "horario"}],
        )
        found = []

        def _search() -> bool:
            """Busca o texto do reembolso e guarda o resultado em found."""
            found[:] = store.similarity_search("prazo do reembolso", k=1)
            return bool(found)

        assert _wait_until(_search)
        assert found[0].metadata["topic"] == "reembolso"
        print(f"search in {temp_namespace!r}: {found[0].page_content}")
        assert temp_namespace.startswith("selftest-")
        assert _wait_until(lambda: temp_namespace in manager.list_namespaces())
        assert manager.delete_namespace(temp_namespace)
        assert _wait_until(lambda: temp_namespace not in manager.list_namespaces())
        print(f"created and deleted namespace {temp_namespace!r}")

    print("vector_store: ok")
