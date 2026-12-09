"""Índices do Pinecone: criar (conferindo a configuração de um já existente), apagar, listar e descrever.

Como testar, na raiz do repositório:
    uv run python src/vector_store/pinecone/index_manager.py           (só leitura)
    uv run python src/vector_store/pinecone/index_manager.py --write   (cria e apaga um índice temporário)

Confere: regras de nome (aceita "meu-indice-1", recusa maiúsculas, "_", hífen nas pontas e nomes longos) e lista
os índices da conta com dimensão, métrica, se é serverless e a proteção. Com --write: cria "deep-agents-selftest"
sem proteção e com dimensão 8, confere que pedir o mesmo nome com outra dimensão dá VectorStoreConfigError e o apaga.
Esperado na última linha: "index_manager: ok". Precisa de PINECONE_API_KEY no .env; sem custo de embedding
(o --write leva alguns segundos e ocupa uma vaga de índice da conta enquanto roda).
"""

import logging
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
    INDEX_READY_TIMEOUT_S,
    METRIC,
    REGION,
)
from src.vector_store.pinecone.errors import (  # noqa: E402
    InvalidInputError,
    VectorStoreConfigError,
    guarded,
)
from src.vector_store.pinecone.pinecone_client import PineconeClient, sdk_call  # noqa: E402
from src.vector_store.pinecone.records import IndexInfo  # noqa: E402

logger = logging.getLogger("vector_store.PineconeIndexManager")

_INDEX_NAME_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$")


class PineconeIndexManager:
    """Gerencia os índices da conta: criar, apagar, listar e descrever.

    Parâmetros:
        client: PineconeClient já configurado (a conexão vem dele).
    """

    def __init__(self, client: PineconeClient) -> None:
        """Guarda o cliente. Sem rede."""
        self._client = client

    @staticmethod
    @guarded()
    def validate_name(name: str) -> str:
        """Devolve o nome se seguir a regra do Pinecone (minúsculas, dígitos e hífen, até 45); senão, erro."""
        if not isinstance(name, str) or len(name) > INDEX_NAME_MAX_LENGTH or not _INDEX_NAME_PATTERN.match(name):
            raise InvalidInputError(
                f"invalid index name {str(name)[:60]!r}: use lowercase letters, digits and '-', starting and "
                f"ending with a letter or digit, up to {INDEX_NAME_MAX_LENGTH} characters"
            )
        return name

    @guarded()
    def list_indexes(self) -> list[str]:
        """Nomes dos índices da conta."""
        indexes = sdk_call(lambda: self._client.client.list_indexes(), "list indexes")
        return [index.name for index in indexes]

    @guarded()
    def describe_index(self, name: str) -> IndexInfo | None:
        """Descrição do índice, ou None se ele não existe."""
        if not self._client.has_index(name):
            return None
        model = sdk_call(lambda: self._client.client.describe_index(name), f"describe index {name!r}")
        spec = model.to_dict().get("spec") or {}
        return IndexInfo(
            name=model.name,
            dimension=int(model.dimension),
            metric=str(model.metric),
            ready=bool(model.status.ready),
            serverless=spec.get("serverless") is not None,
            deletion_protection=str(model.deletion_protection) == "enabled",
        )

    @guarded()
    def create_index(self, name: str, dimension: int = DIMENSIONS,
                     deletion_protection: bool = DELETION_PROTECTION) -> IndexInfo:
        """Cria um índice serverless e espera ficar pronto; se já existe, confere dimensão e métrica.

        Parâmetros:
            name: nome do índice.
            dimension: tamanho dos vetores (o do modelo de embedding).
            deletion_protection: liga a proteção contra exclusão (desligue só em índices temporários).
        """
        self.validate_name(name)
        existing = self.describe_index(name)
        if existing is not None:
            differences = []
            if existing.dimension != dimension:
                differences.append(f"dimension {existing.dimension} (expected {dimension})")
            if existing.metric != METRIC:
                differences.append(f"metric {existing.metric!r} (expected {METRIC!r})")
            if differences:
                raise VectorStoreConfigError(f"index {name!r} already exists with " + ", ".join(differences))
            logger.info("index %r already exists with the expected configuration", name)
            return existing
        sdk_call(lambda: self._client.client.create_index(
            name=name,
            spec=ServerlessSpec(cloud=CLOUD, region=REGION),
            dimension=dimension,
            metric=METRIC,
            deletion_protection="enabled" if deletion_protection else "disabled",
            timeout=INDEX_READY_TIMEOUT_S,
        ), f"create index {name!r}")
        logger.info("index %r created (dimension=%d, metric=%s, protected=%s)", name, dimension, METRIC,
                    deletion_protection)
        created = self.describe_index(name)
        if created is None:
            raise VectorStoreConfigError(f"index {name!r} was created but is not listed yet; try again shortly")
        return created

    @guarded()
    def delete_index(self, name: str) -> bool:
        """Apaga o índice e todos os vetores dele; False se ele não existia. Índice protegido é recusado."""
        info = self.describe_index(name)
        if info is None:
            logger.info("index %r does not exist, nothing deleted", name)
            return False
        if info.deletion_protection:
            raise VectorStoreConfigError(f"index {name!r} has deletion protection; disable it in the Pinecone "
                                         f"console (or with configure_index) before deleting")
        sdk_call(lambda: self._client.client.delete_index(name), f"delete index {name!r}")
        logger.info("index %r deleted", name)
        return True


if __name__ == "__main__":
    LogManager().setup()

    assert PineconeIndexManager.validate_name("meu-indice-1") == "meu-indice-1"
    logging.getLogger("vector_store").setLevel(logging.CRITICAL)
    for bad_name in ("Meu-Indice", "meu_indice", "-meu", "meu-", "a" * 46, ""):
        try:
            PineconeIndexManager.validate_name(bad_name)
        except InvalidInputError:
            pass
        else:
            raise AssertionError(f"{bad_name!r} should be rejected")
    logging.getLogger("vector_store").setLevel(logging.NOTSET)

    manager = PineconeIndexManager(PineconeClient())
    for index_name in manager.list_indexes():
        info = manager.describe_index(index_name)
        print(f"{index_name}: dimension={info.dimension} metric={info.metric} ready={info.ready} "
              f"serverless={info.serverless} protected={info.deletion_protection}")

    if "--write" in sys.argv:
        temp_name = "deep-agents-selftest"
        try:
            created = manager.create_index(temp_name, dimension=8, deletion_protection=False)
            assert created.ready and created.dimension == 8 and created.serverless
            assert manager.create_index(temp_name, dimension=8, deletion_protection=False) == created
            logging.getLogger("vector_store").setLevel(logging.CRITICAL)
            try:
                manager.create_index(temp_name, dimension=16, deletion_protection=False)
            except VectorStoreConfigError:
                pass
            else:
                raise AssertionError("a different dimension should be refused")
            logging.getLogger("vector_store").setLevel(logging.NOTSET)
            assert temp_name in manager.list_indexes()
        finally:
            manager.delete_index(temp_name)
        assert manager.delete_index(temp_name) is False
        print(f"created and deleted {temp_name!r}")

    print("index_manager: ok")
