"""Namespaces de um índice do Pinecone: abrir um VectorStore por namespace, listar e apagar namespaces.

Como testar, na raiz do repositório (sem custo, sem rede: índice e cliente falsos):
    uv run python src/vector_store/pinecone/vector_store_manager.py

Confere: regras de nome de namespace, namespace padrão, open com índice pronto (devolve VectorStore com a dimensão
do índice), inexistente, não pronto e não serverless (VectorStoreConfigError), listar e apagar namespaces.
Esperado na última linha: "vector_store_manager: ok".
"""

import logging
import sys
from pathlib import Path

from langchain_core.embeddings import Embeddings

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.logging import LogManager  # noqa: E402
from src.vector_store.pinecone.config import (  # noqa: E402
    DIMENSIONS,
    EMBEDDING_BATCH_SIZE,
    EMBEDDING_MODEL,
    NAMESPACE,
    NAMESPACE_MAX_LENGTH,
)
from src.vector_store.pinecone.errors import (  # noqa: E402
    InvalidInputError,
    VectorStoreConfigError,
    guarded,
)
from src.vector_store.pinecone.index_manager import PineconeIndexManager  # noqa: E402
from src.vector_store.pinecone.pinecone_client import PineconeClient, sdk_call  # noqa: E402
from src.vector_store.pinecone.vector_store import VectorStore  # noqa: E402

logger = logging.getLogger("vector_store.PineconeVectorStoreManager")


class PineconeVectorStoreManager:
    """Abre VectorStores sobre o índice padrão do cliente, um por namespace, e cuida dos namespaces.

    Parâmetros:
        client: PineconeClient já configurado (a conexão e o índice padrão vêm dele).
        indexes: PineconeIndexManager, para conferir o índice antes de abrir.
        embedding: modelo de embedding; sem ele, OpenAIEmbeddings com o modelo e as dimensões do config.
        default_namespace: namespace padrão; sem ele, o NAMESPACE do config.
    """

    def __init__(self, client: PineconeClient, indexes: PineconeIndexManager, embedding: Embeddings | None = None,
                 default_namespace: str | None = None) -> None:
        """Guarda as dependências e valida o namespace padrão. Sem rede."""
        self._client = client
        self._indexes = indexes
        self._embedding = embedding
        self.default_namespace = self.validate_namespace(default_namespace or NAMESPACE)

    @property
    def embedding(self) -> Embeddings:
        """Modelo de embedding: o injetado ou o da OpenAI, criado no primeiro uso."""
        if self._embedding is None:
            from langchain_openai import OpenAIEmbeddings

            try:
                self._embedding = OpenAIEmbeddings(model=EMBEDDING_MODEL, dimensions=DIMENSIONS,
                                                   chunk_size=EMBEDDING_BATCH_SIZE)
            except Exception as error:
                raise VectorStoreConfigError(f"failed to create the embedding model {EMBEDDING_MODEL!r} "
                                             f"({type(error).__name__}); check OPENAI_API_KEY") from error
            logger.debug("embedding model %r created", EMBEDDING_MODEL)
        return self._embedding

    @staticmethod
    @guarded()
    def validate_namespace(namespace: str) -> str:
        """Devolve o namespace se for texto não vazio de até NAMESPACE_MAX_LENGTH caracteres."""
        if not isinstance(namespace, str) or not namespace.strip() or len(namespace) > NAMESPACE_MAX_LENGTH:
            raise InvalidInputError(f"invalid namespace {str(namespace)[:60]!r}: it must not be empty nor longer "
                                    f"than {NAMESPACE_MAX_LENGTH} characters")
        return namespace

    @guarded()
    def open(self, namespace: str | None = None) -> VectorStore:
        """VectorStore do namespace (o padrão, se nenhum for dado), depois de conferir que o índice serve."""
        resolved = self.validate_namespace(namespace) if namespace is not None else self.default_namespace
        name = self._client.index_name
        info = self._indexes.describe_index(name)
        if info is None:
            raise VectorStoreConfigError(f"index {name!r} not found")
        if not info.ready:
            raise VectorStoreConfigError(f"index {name!r} is not ready yet")
        if not info.serverless:
            raise VectorStoreConfigError(f"index {name!r} is not serverless; listing by id prefix needs serverless")
        store = VectorStore(self._client.index(), resolved, self.embedding, info.dimension)
        logger.info("vector store open (index=%r, namespace=%r)", name, resolved)
        return store

    @guarded()
    def list_namespaces(self) -> dict[str, int]:
        """Namespaces do índice padrão com o total de vetores de cada um."""
        index = self._client.index()
        stats = sdk_call(lambda: index.describe_index_stats(), f"read stats of {self._client.index_name!r}")
        return {name: int(info.vector_count) for name, info in (stats.namespaces or {}).items()}

    @guarded()
    def delete_namespace(self, namespace: str) -> bool:
        """Apaga o namespace e todos os vetores dele; False se ele não existia."""
        self.validate_namespace(namespace)
        if namespace not in self.list_namespaces():
            logger.info("namespace %r does not exist, nothing deleted", namespace)
            return False
        index = self._client.index()
        sdk_call(lambda: index.delete_namespace(namespace=namespace), f"delete namespace {namespace!r}")
        logger.info("namespace %r deleted", namespace)
        return True


if __name__ == "__main__":
    from langchain_core.documents import Document
    from langchain_core.embeddings import DeterministicFakeEmbedding

    from src.vector_store.pinecone.records import IndexInfo
    from src.vector_store.pinecone.test.fakes import FakeClient, FakeIndexManager

    LogManager().setup()
    logging.getLogger("vector_store").setLevel(logging.CRITICAL)

    def expect_config_error(manager: PineconeVectorStoreManager) -> None:
        """Confere que open recusa o índice."""
        try:
            manager.open()
        except VectorStoreConfigError:
            return
        raise AssertionError("open should refuse the index")

    for bad_namespace in ("", "   ", "n" * (NAMESPACE_MAX_LENGTH + 1)):
        try:
            PineconeVectorStoreManager.validate_namespace(bad_namespace)
        except InvalidInputError:
            pass
        else:
            raise AssertionError(f"{bad_namespace[:10]!r} should be rejected")

    ready = IndexInfo("fake-index", 8, "cosine", ready=True, serverless=True, deletion_protection=True)
    client = FakeClient()
    manager = PineconeVectorStoreManager(client, FakeIndexManager(ready), DeterministicFakeEmbedding(size=8))
    assert manager.default_namespace == NAMESPACE
    store = manager.open("clientes")
    assert store.namespace == "clientes"
    assert manager.open().namespace == NAMESPACE
    store.write_document("doc", [Document(page_content="olá")])
    manager.open("outro").write_document("doc", [Document(page_content="oi"), Document(page_content="tchau")])
    assert manager.list_namespaces() == {"clientes": 1, "outro": 2}
    assert manager.delete_namespace("outro") is True
    assert manager.delete_namespace("outro") is False
    assert manager.list_namespaces() == {"clientes": 1}

    for info in (None, IndexInfo("fake-index", 8, "cosine", False, True, True),
                 IndexInfo("fake-index", 8, "cosine", True, False, True)):
        expect_config_error(PineconeVectorStoreManager(client, FakeIndexManager(info),
                                                       DeterministicFakeEmbedding(size=8)))
    print("vector_store_manager: ok")
