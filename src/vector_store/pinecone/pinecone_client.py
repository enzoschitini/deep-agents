"""Conexão com o Pinecone: lê a chave, cria o cliente do SDK e entrega o índice. Sem namespaces nem vector store.

Como testar, na raiz do repositório:
    uv run python src/vector_store/pinecone/pinecone_client.py
    $env:DEEP_AGENTS_LOG_LEVEL="INFO"; uv run python src/vector_store/pinecone/pinecone_client.py   (mostra os logs)

Confere: com PINECONE_API_KEY no .env conecta, confirma que o índice padrão (INDEX_NAME do config) existe e lê as
estatísticas dele (total de vetores por namespace). Sem a chave, falha com erro claro.
Esperado na última linha: "pinecone_client: ok". Sem custo de embedding.
"""

import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from pinecone import Pinecone
from pinecone.db_data import Index

load_dotenv()

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.logging import LogManager  # noqa: E402
from src.vector_store.pinecone.config import INDEX_NAME  # noqa: E402

logger = logging.getLogger("vector_store.PineconeClient")


class PineconeClient:
    """Abre a conexão com o Pinecone e devolve o índice pronto para uso.

    A chave vem sempre de PINECONE_API_KEY (variável de ambiente ou .env, via dotenv).

    Parâmetros:
        index_name: índice padrão; sem ele, usa o INDEX_NAME do config.
    """

    def __init__(self, index_name: str | None = None) -> None:
        """Resolve chave e índice; a conexão só é aberta no primeiro uso."""
        try:
            self.api_key = os.getenv("PINECONE_API_KEY")
            if not self.api_key:
                raise EnvironmentError("PINECONE_API_KEY not found")
            self.index_name = index_name or INDEX_NAME
            self._client: Pinecone | None = None
            self._indexes: dict[str, Index] = {}
        except Exception:
            logger.exception("failed to configure the Pinecone client")
            raise

    @property
    def client(self) -> Pinecone:
        """Cliente do SDK, criado uma vez só."""
        try:
            if self._client is None:
                self._client = Pinecone(api_key=self.api_key)
                logger.info("Pinecone client created")
            return self._client
        except Exception:
            logger.exception("failed to create the Pinecone client")
            raise

    def has_index(self, index_name: str | None = None) -> bool:
        """Diz se o índice existe na conta."""
        name = index_name or self.index_name
        try:
            exists = self.client.has_index(name)
            logger.info("index %r exists: %s", name, exists)
            return exists
        except Exception:
            logger.exception("failed to check the index %r", name)
            raise

    def index(self, index_name: str | None = None) -> Index:
        """Handle do índice (o padrão, se nenhum for dado), reaproveitado entre chamadas."""
        name = index_name or self.index_name
        try:
            if name not in self._indexes:
                self._indexes[name] = self.client.Index(name)
                logger.info("connected to index %r", name)
            return self._indexes[name]
        except Exception:
            logger.exception("failed to connect to the index %r", name)
            raise


if __name__ == "__main__":
    LogManager().setup()

    pinecone_client = PineconeClient()
    assert pinecone_client.has_index(), f"index {pinecone_client.index_name!r} not found"
    index = pinecone_client.index()
    assert pinecone_client.index() is index
    stats = index.describe_index_stats()
    print(f"index  : {pinecone_client.index_name}")
    print(f"vectors: {stats.total_vector_count}")
    for name, info in (stats.namespaces or {}).items():
        print(f"  {name or '(empty)'}: {info.vector_count}")

    print("pinecone_client: ok")
