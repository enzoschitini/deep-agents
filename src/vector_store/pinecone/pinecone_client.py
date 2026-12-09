"""Conexão com o Pinecone (chave, cliente do SDK, handles de índice) e sdk_call, a fronteira única com o SDK.

sdk_call é o único lugar que conhece as exceções do Pinecone: traduz cada uma para um erro do módulo e repete o
HTTP 429 (limite de requisições), que o SDK não repete sozinho.

Como testar, na raiz do repositório:
    uv run python src/vector_store/pinecone/pinecone_client.py
    $env:DEEP_AGENTS_LOG_LEVEL="INFO"; uv run python src/vector_store/pinecone/pinecone_client.py   (mostra os logs)

Confere, sem rede: sdk_call com exceções falsas (429 duas vezes e depois ok, 429 esgotado, 400, 401, 404, 503,
erro de protocolo e timeout) e chave ausente como VectorStoreConfigError. Com PINECONE_API_KEY no .env, também
conecta, confirma que o índice padrão existe e lê as estatísticas dele (sem custo de embedding).
Esperado na última linha: "pinecone_client: ok".
"""

import json
import logging
import os
import sys
import time
from collections.abc import Callable
from pathlib import Path

from dotenv import load_dotenv
from pinecone.db_data import Index
from pinecone.exceptions import (
    PineconeApiException,
    PineconeApiTypeError,
    PineconeApiValueError,
    PineconeProtocolError,
)
from urllib3.exceptions import MaxRetryError, ProtocolError

from pinecone import Pinecone

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.logging import LogManager  # noqa: E402
from src.vector_store.pinecone.config import (  # noqa: E402
    INDEX_NAME,
    RATE_LIMIT_BACKOFF_S,
    RATE_LIMIT_RETRIES,
)
from src.vector_store.pinecone.errors import (  # noqa: E402
    InvalidInputError,
    VectorStoreConfigError,
    VectorStoreError,
    VectorStoreUnavailableError,
)

API_KEY_VAR = "PINECONE_API_KEY"
REASON_MAX_LENGTH = 300

logger = logging.getLogger("vector_store.PineconeClient")


def sdk_call[T](operation: Callable[[], T], action: str) -> T:
    """Executa operation (uma chamada ao SDK) traduzindo as falhas para erros do módulo.

    Parâmetros:
        operation: função sem argumentos que faz uma chamada ao Pinecone.
        action: o que está sendo feito, para as mensagens (ex.: "upsert 32 vectors into 'default'").
    """
    for attempt in range(RATE_LIMIT_RETRIES + 1):
        try:
            return operation()
        except PineconeApiException as error:
            if error.status == 429 and attempt < RATE_LIMIT_RETRIES:
                wait = RATE_LIMIT_BACKOFF_S * 2**attempt
                logger.warning("%s: rate limited (429); retry %d/%d in %.0f s",
                               action, attempt + 1, RATE_LIMIT_RETRIES, wait)
                time.sleep(wait)
                continue
            raise _translate(error, action) from error
        except (PineconeApiValueError, PineconeApiTypeError) as error:
            raise InvalidInputError(f"{action}: rejected by the Pinecone SDK ({type(error).__name__})") from error
        except (PineconeProtocolError, MaxRetryError, ProtocolError, TimeoutError, ConnectionError) as error:
            raise VectorStoreUnavailableError(f"{action}: Pinecone unreachable ({type(error).__name__})") from error
    raise AssertionError("unreachable")


def _translate(error: PineconeApiException, action: str) -> VectorStoreError:
    """Erro do módulo para uma resposta HTTP de erro do Pinecone."""
    status = error.status
    reason = _reason(error)
    if status in (400, 422):
        return InvalidInputError(f"{action}: rejected by Pinecone ({status}): {reason}")
    if status in (401, 403):
        return VectorStoreConfigError(f"{action}: access denied ({status}); check {API_KEY_VAR}")
    if status == 404:
        return VectorStoreConfigError(f"{action}: not found (404): {reason}")
    if status == 429:
        return VectorStoreUnavailableError(f"{action}: still rate limited after {RATE_LIMIT_RETRIES} retries")
    if isinstance(status, int) and 400 <= status < 500:
        return VectorStoreConfigError(f"{action}: refused by Pinecone ({status}): {reason}")
    return VectorStoreUnavailableError(f"{action}: Pinecone failed ({status}): {reason}")


def _reason(error: PineconeApiException) -> str:
    """Mensagem curta do Pinecone: o "message" do corpo JSON, ou o reason HTTP."""
    body = error.body
    if isinstance(body, bytes):
        body = body.decode("utf-8", errors="replace")
    message = None
    if isinstance(body, str) and body:
        try:
            parsed = json.loads(body)
            if isinstance(parsed, dict):
                inner = parsed.get("error")
                message = parsed.get("message") or (inner.get("message") if isinstance(inner, dict) else inner)
        except ValueError:
            message = body
    text = str(message or error.reason or "no reason given").strip()
    return text[:REASON_MAX_LENGTH]


class PineconeClient:
    """Abre a conexão com o Pinecone e entrega os handles de índice.

    A chave vem de PINECONE_API_KEY (variável de ambiente ou .env da raiz). Nada vai à rede no construtor.

    Parâmetros:
        index_name: índice padrão; sem ele, usa o INDEX_NAME do config.
    """

    def __init__(self, index_name: str | None = None) -> None:
        """Lê a chave; sem ela, VectorStoreConfigError."""
        load_dotenv(_ROOT / ".env", override=False)
        api_key = os.getenv(API_KEY_VAR)
        if not api_key or not api_key.strip():
            raise VectorStoreConfigError(f"{API_KEY_VAR} not found in the environment or in .env")
        self._api_key = api_key.strip()
        self.index_name = index_name or INDEX_NAME
        self._client: Pinecone | None = None
        self._indexes: dict[str, Index] = {}

    @property
    def client(self) -> Pinecone:
        """Cliente do SDK, criado no primeiro uso."""
        if self._client is None:
            self._client = Pinecone(api_key=self._api_key)
            logger.debug("Pinecone client created")
        return self._client

    def has_index(self, index_name: str | None = None) -> bool:
        """Diz se o índice (o padrão, se nenhum for dado) existe na conta."""
        name = index_name or self.index_name
        return sdk_call(lambda: self.client.has_index(name), f"check index {name!r}")

    def index(self, index_name: str | None = None) -> Index:
        """Handle do índice (o padrão, se nenhum for dado), reaproveitado entre chamadas (guarda o pool HTTP)."""
        name = index_name or self.index_name
        if name not in self._indexes:
            self._indexes[name] = sdk_call(lambda: self.client.Index(name), f"connect to index {name!r}")
            logger.info("connected to index %r", name)
        return self._indexes[name]


if __name__ == "__main__":
    LogManager().setup()

    waits: list[float] = []
    time.sleep = waits.append

    def script(*outcomes):
        """Operação falsa que levanta cada exceção de outcomes em ordem e devolve o primeiro valor que não é exceção."""
        remaining = list(outcomes)

        def operation():
            """Próximo resultado do roteiro."""
            outcome = remaining.pop(0)
            if isinstance(outcome, BaseException):
                raise outcome
            return outcome

        return operation

    assert sdk_call(script(PineconeApiException(status=429), PineconeApiException(status=429), "ok"), "test") == "ok"
    assert waits == [RATE_LIMIT_BACKOFF_S, RATE_LIMIT_BACKOFF_S * 2]
    expected = [
        ([PineconeApiException(status=429)] * (RATE_LIMIT_RETRIES + 1), VectorStoreUnavailableError),
        ([PineconeApiException(status=400, reason="Bad Request")], InvalidInputError),
        ([PineconeApiException(status=401)], VectorStoreConfigError),
        ([PineconeApiException(status=404, reason="Not Found")], VectorStoreConfigError),
        ([PineconeApiException(status=503, reason="Service Unavailable")], VectorStoreUnavailableError),
        ([PineconeProtocolError("connection reset")], VectorStoreUnavailableError),
        ([TimeoutError("index not ready")], VectorStoreUnavailableError),
        ([PineconeApiValueError("bad type")], InvalidInputError),
    ]
    for outcomes, error_type in expected:
        try:
            sdk_call(script(*outcomes), "test")
        except error_type as error:
            assert error.__cause__ is not None
        else:
            raise AssertionError(f"{outcomes[0]!r} should become {error_type.__name__}")
    bad_request = PineconeApiException(status=400)
    bad_request.body = b'{"code": 3, "message": "Invalid filter operator $foo"}'
    assert _reason(bad_request) == "Invalid filter operator $foo"
    try:
        sdk_call(script(KeyError("bug")), "test")
    except KeyError:
        pass
    else:
        raise AssertionError("errors that are not from the SDK should pass through")

    saved_key = os.environ.pop(API_KEY_VAR, None)
    os.environ[API_KEY_VAR] = ""
    try:
        PineconeClient()
    except VectorStoreConfigError:
        pass
    else:
        raise AssertionError("missing key should be a VectorStoreConfigError")
    finally:
        os.environ.pop(API_KEY_VAR, None)
        if saved_key is not None:
            os.environ[API_KEY_VAR] = saved_key
    print("sdk_call: ok")

    try:
        pinecone_client = PineconeClient()
    except VectorStoreConfigError:
        print(f"{API_KEY_VAR} not set: skipping the check against the real index")
    else:
        assert pinecone_client.has_index(), f"index {pinecone_client.index_name!r} not found"
        index = pinecone_client.index()
        assert pinecone_client.index() is index
        stats = index.describe_index_stats()
        print(f"index  : {pinecone_client.index_name}")
        print(f"vectors: {stats.total_vector_count}")
        for name, info in (stats.namespaces or {}).items():
            print(f"  {name or '(empty)'}: {info.vector_count}")
    print("pinecone_client: ok")
