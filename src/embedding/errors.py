"""Erros do fluxo de embedding, com a mensagem que a tela mostra e o status HTTP.

Como testar, na raiz do repositório (sem custo, sem rede):
    uv run python src/embedding/errors.py

Confere: uma falha inesperada chega como EmbeddingError com status 500 e a causa encadeada.
Esperado na última linha: "errors: ok".
"""

import functools
import logging
from collections.abc import Callable

LOGGER_NAME = "embedding"


class EmbeddingError(Exception):
    """Falha prevista do fluxo. Parâmetros: message (mostrada ao usuário), status (HTTP)."""

    def __init__(self, message: str, status: int = 400) -> None:
        """Guarda a mensagem e o status."""
        super().__init__(message)
        self.message = message
        self.status = status


def guarded[**P, R](function: Callable[P, R]) -> Callable[P, R]:
    """Registra a falha de function: EmbeddingError passa, o resto vira EmbeddingError 500."""
    logger = logging.getLogger(f"{LOGGER_NAME}.{function.__qualname__}")

    @functools.wraps(function)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        """Executa function aplicando a política de erros."""
        try:
            return function(*args, **kwargs)
        except EmbeddingError as error:
            logger.warning("%s: %s", error.status, error.message)
            raise
        except Exception as error:
            logger.exception("unexpected failure")
            raise EmbeddingError("Unexpected error. Check the server log.", 500) from error

    return wrapper


if __name__ == "__main__":

    @guarded
    def broken() -> None:
        """Falha de propósito."""
        raise KeyError("boom")

    logging.getLogger(LOGGER_NAME).setLevel(logging.CRITICAL)
    try:
        broken()
    except EmbeddingError as error:
        assert error.status == 500 and isinstance(error.__cause__, KeyError)
    else:
        raise AssertionError("should fail")
    print("errors: ok")
