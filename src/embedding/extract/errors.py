"""Erros da extração e a política única de tratamento e registro.

Como testar, na raiz do repositório:
    uv run python src/embedding/extract/errors.py

Confere: uma falha inesperada chega como ConversionError, com a causa encadeada, e é registrada uma vez só.
Esperado na última linha: "errors: ok".
"""

import functools
import logging
from collections.abc import Callable

LOGGER_NAME = "embedding.extract"


class ExtractionError(ValueError):
    """Base dos erros da extração (continua sendo ValueError, como antes).

    Parâmetros:
        message: descrição da falha, sem conteúdo do arquivo.
    """

    def __init__(self, message: str) -> None:
        """Guarda message e marca o erro como ainda não registrado."""
        super().__init__(message)
        self.logged = False


class UnsupportedFormatError(ExtractionError):
    """Extensão sem conversor. Parâmetros: message."""


class ConversionError(ExtractionError):
    """Arquivo que não pôde ser convertido. Parâmetros: message."""


def guarded[**P, R](
    failure: type[ExtractionError] = ConversionError,
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Trata e registra erros de uma função. failure: tipo usado para erros não previstos."""

    def decorate(function: Callable[P, R]) -> Callable[P, R]:
        """Envolve function com a política de erros."""
        logger = logging.getLogger(f"{LOGGER_NAME}.{function.__qualname__}")

        @functools.wraps(function)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            """Executa function, registrando cada falha uma única vez."""
            try:
                return function(*args, **kwargs)
            except ExtractionError as error:
                _report(logger, error)
                raise
            except Exception as error:
                wrapped = failure(f"Falha inesperada em {function.__qualname__} ({type(error).__name__}: {error})")
                _report(logger, wrapped, error)
                raise wrapped from error

        return wrapper

    return decorate


def _report(logger: logging.Logger, error: ExtractionError, cause: BaseException | None = None) -> None:
    """Registra error uma vez. logger: destino; cause: exceção original, mostrada só em DEBUG."""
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

    @guarded()
    def inner() -> None:
        """Falha de propósito."""
        raise KeyError("quebrou")

    @guarded(UnsupportedFormatError)
    def outer() -> None:
        """Repassa a falha de inner."""
        inner()

    try:
        outer()
    except ConversionError as error:
        assert isinstance(error, ValueError)
        assert isinstance(error.__cause__, KeyError)
    else:
        raise AssertionError("a falha deveria chegar como ConversionError")
    assert len([record for record in records if record.levelno == logging.ERROR]) == 1
    print("errors: ok")
