"""Estrutura do banco no Pinecone: criar, apagar, listar e descrever índices, com validação dos nomes.

Como testar, na raiz do repositório:
    uv run python src/vector_store/pinecone/index_manager.py           (só leitura)
    uv run python src/vector_store/pinecone/index_manager.py --write   (cria e apaga um índice temporário)

Confere: regras de nome (aceita "meu-indice-1", recusa maiúsculas, "_", hífen nas pontas e nomes longos) e lista
os índices da conta com dimensão e métrica. Com --write cria "deep-agents-selftest", confere que ele aparece e
o apaga. Esperado na última linha: "index_manager: ok". Precisa de PINECONE_API_KEY no .env; sem custo de embedding
(o --write leva uns segundos e ocupa uma vaga de índice da conta enquanto roda).
"""

import logging
import os
import re
import sys
from pathlib import Path

from pinecone import ServerlessSpec

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.logging import LogManager  # noqa: E402
from src.vector_store.pinecone.config import (  # noqa: E402
    CLOUD,
    DELETION_PROTECTION,
    DIMENSIONS,
    INDEX_NAME_MAX_LENGTH,
    METRIC,
    REGION,
    REGION_ENV,
)
from src.vector_store.pinecone.pinecone_client import PineconeClient  # noqa: E402

logger = logging.getLogger("vector_store.PineconeIndexManager")

_INDEX_NAME_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$")


class PineconeIndexManager:
    """Gerencia os índices da conta: criar, apagar, listar e descrever.

    Parâmetros:
        client: PineconeClient já configurado (a conexão vem dele).
    """

    def __init__(self, client: PineconeClient) -> None:
        """Guarda o cliente de conexão."""
        try:
            self.client = client
        except Exception:
            logger.exception("failed to build the index manager")
            raise

    @staticmethod
    def validate_name(name: str) -> str:
        """Devolve o nome se seguir a regra do Pinecone (minúsculas, números e hífen, até 45); senão, ValueError."""
        try:
            if len(name) > INDEX_NAME_MAX_LENGTH or not _INDEX_NAME_PATTERN.match(name):
                raise ValueError(
                    f"invalid index name {name!r}: use lowercase letters, digits and '-', "
                    f"starting and ending with a letter or digit, up to {INDEX_NAME_MAX_LENGTH} characters"
                )
            return name
        except Exception:
            logger.exception("index name rejected: %r", name)
            raise

    def list_indexes(self) -> list[str]:
        """Nomes dos índices da conta."""
        try:
            names = [index.name for index in self.client.client.list_indexes()]
            logger.info("%d indexes found", len(names))
            return names
        except Exception:
            logger.exception("failed to list the indexes")
            raise

    def describe_index(self, name: str) -> dict:
        """Dimensão, métrica, host, status e proteção contra exclusão do índice."""
        try:
            model = self.client.client.describe_index(name)
            return {
                "name": model.name,
                "dimension": model.dimension,
                "metric": model.metric,
                "host": model.host,
                "ready": model.status.ready,
                "deletion_protection": model.deletion_protection,
            }
        except Exception:
            logger.exception("failed to describe the index %r", name)
            raise

    def create_index(
        self,
        name: str,
        dimension: int = DIMENSIONS,
        metric: str = METRIC,
        cloud: str = CLOUD,
        region: str | None = None,
        deletion_protection: str = DELETION_PROTECTION,
    ) -> dict:
        """Cria um índice serverless e espera ficar pronto; se já existir, só o descreve."""
        try:
            self.validate_name(name)
            if self.client.has_index(name):
                logger.info("index %r already exists, nothing created", name)
                return self.describe_index(name)
            spec = ServerlessSpec(cloud=cloud, region=region or os.getenv(REGION_ENV) or REGION)
            self.client.client.create_index(
                name=name,
                spec=spec,
                dimension=dimension,
                metric=metric,
                deletion_protection=deletion_protection,
            )
            logger.info("index %r created (dimension=%s, metric=%s)", name, dimension, metric)
            return self.describe_index(name)
        except Exception:
            logger.exception("failed to create the index %r", name)
            raise

    def delete_index(self, name: str) -> bool:
        """Apaga o índice e todos os vetores dele; devolve False se ele não existia."""
        try:
            if not self.client.has_index(name):
                logger.info("index %r does not exist, nothing deleted", name)
                return False
            self.client.client.delete_index(name)
            logger.info("index %r deleted", name)
            return True
        except Exception:
            logger.exception("failed to delete the index %r", name)
            raise


if __name__ == "__main__":
    LogManager().setup()

    assert PineconeIndexManager.validate_name("meu-indice-1") == "meu-indice-1"
    for bad_name in ("Meu-Indice", "meu_indice", "-meu", "meu-", "a" * 46, ""):
        try:
            PineconeIndexManager.validate_name(bad_name)
            raise AssertionError(f"{bad_name!r} should be rejected")
        except ValueError:
            pass

    manager = PineconeIndexManager(PineconeClient())
    for index_name in manager.list_indexes():
        info = manager.describe_index(index_name)
        print(f"{index_name}: dimension={info['dimension']} metric={info['metric']} ready={info['ready']}")

    if "--write" in sys.argv:
        temp_name = "deep-agents-selftest"
        created = manager.create_index(temp_name)
        assert created["ready"] and created["dimension"] == DIMENSIONS
        assert temp_name in manager.list_indexes()
        assert manager.delete_index(temp_name)
        assert manager.delete_index(temp_name) is False
        print(f"created and deleted {temp_name!r}")

    print("index_manager: ok")
