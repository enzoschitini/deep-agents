"""Erros do vector store e a política única de tratamento e registro (decorador guarded).

Como testar, na raiz do repositório (sem custo, sem rede):
    uv run python src/vector_store/pinecone/errors.py

Confere: os tipos herdam do que o chamador espera (ValueError, LookupError), pending_cleanup é guardado, uma falha
inesperada chega como VectorStoreError com a causa encadeada e cada falha é registrada uma vez só, mesmo passando
por duas funções protegidas.
Esperado na última linha: "errors: ok".
"""

import functools
import logging
import sys
from collections.abc import Callable, Iterable
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

LOGGER_NAME = "vector_store"


class VectorStoreError(Exception):
    """Base de toda falha que sai do módulo.

    Parâmetros:
        message: descrição da falha, só com ids, nomes, chaves e números (nunca texto nem valores de metadados).
    """

    def __init__(self, message: str) -> None:
        """Guarda message e marca o erro como ainda não registrado."""
        super().__init__(message)
        self.logged = False


class VectorStoreConfigError(VectorStoreError):
    """Ambiente ou configuração errados (chave, índice, dimensão, proteção). Repetir não adianta."""


class InvalidInputError(VectorStoreError, ValueError):
    """Chamada inválida (nome, id, metadado, filtro, k). Nada foi gravado."""


class DocumentNotFoundError(VectorStoreError, LookupError):
    """Documento sem vetores no namespace."""


class VectorStoreUnavailableError(VectorStoreError):
    """Pinecone ou provedor de embedding indisponíveis. Repetir a mesma operação mais tarde converge.

    Parâmetros:
        message: descrição da falha.
        pending_cleanup: ids que ficaram para trás no índice e que a repetição da operação vai apagar.
    """

    def __init__(self, message: str, pending_cleanup: Iterable[str] = ()) -> None:
        """Guarda a mensagem e os ids pendentes."""
        super().__init__(message)
        self.pending_cleanup: tuple[str, ...] = tuple(pending_cleanup)


def guarded[**P, R]() -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Decorador dos métodos públicos: erro do módulo passa, outro vira VectorStoreError; registra uma vez."""

    def decorate(function: Callable[P, R]) -> Callable[P, R]:
        """Envolve function com a política de erros."""
        logger = logging.getLogger(f"{LOGGER_NAME}.{function.__qualname__}")

        @functools.wraps(function)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            """Executa function, registrando cada falha uma única vez."""
            try:
                return function(*args, **kwargs)
            except VectorStoreError as error:
                _report(logger, error, error.__cause__)
                raise
            except Exception as error:
                wrapped = VectorStoreError(f"unexpected failure in {function.__qualname__} ({type(error).__name__})")
                _report(logger, wrapped, error)
                raise wrapped from error

        return wrapper

    return decorate


def _report(logger: logging.Logger, error: VectorStoreError, cause: BaseException | None = None) -> None:
    """Registra error uma vez em ERROR. cause: exceção original, com traceback só em DEBUG."""
    if error.logged:
        logger.debug("propagating %s", type(error).__name__)
        return
    error.logged = True
    trace = (cause or error) if logger.isEnabledFor(logging.DEBUG) else None
    logger.error("%s: %s", type(error).__name__, error, exc_info=trace)


if __name__ == "__main__":
    records: list[logging.LogRecord] = []
    handler = logging.Handler()
    handler.emit = records.append
    logging.getLogger(LOGGER_NAME).addHandler(handler)

    assert isinstance(InvalidInputError("x"), ValueError)
    assert isinstance(DocumentNotFoundError("x"), LookupError)
    assert VectorStoreUnavailableError("x", ["a#1#00000"]).pending_cleanup == ("a#1#00000",)
    assert VectorStoreUnavailableError("x").pending_cleanup == ()

    @guarded()
    def inner() -> None:
        """Falha de propósito com um erro que não é do módulo."""
        raise KeyError("boom")

    @guarded()
    def outer() -> None:
        """Repassa a falha de inner."""
        inner()

    try:
        outer()
    except VectorStoreError as error:
        assert type(error) is VectorStoreError
        assert isinstance(error.__cause__, KeyError)
        assert error.logged
    else:
        raise AssertionError("the failure should arrive as VectorStoreError")
    assert len([record for record in records if record.levelno == logging.ERROR]) == 1

    @guarded()
    def rejects() -> None:
        """Falha com um erro do módulo, que deve passar com o mesmo tipo."""
        raise InvalidInputError("invalid namespace ''")

    try:
        rejects()
    except InvalidInputError:
        pass
    assert len([record for record in records if record.levelno == logging.ERROR]) == 2

    try:
        guarded()(lambda: (_ for _ in ()).throw(KeyboardInterrupt()))()
    except KeyboardInterrupt:
        pass
    print("errors: ok")
