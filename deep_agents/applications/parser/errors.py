"""Erros do parser e a política única de tratamento e registro.

Como testar, na raiz do repositório (sem API):
    uv run python deep_agents/applications/parser/errors.py

Confere: uma falha chega com o tipo certo e é registrada uma única vez.
Esperado na última linha: "errors: ok".
"""

import functools
import logging
from collections.abc import Callable

LOGGER_NAME = "parsers"


class ParserError(Exception):
    """Base de todos os erros do parser.

    Parâmetros:
        message: descrição da falha.
    """

    def __init__(self, message: str) -> None:
        """Guarda message e marca o erro como ainda não registrado."""
        super().__init__(message)
        self.logged = False


class ConfigurationError(ParserError):
    """Configuração, tarefa ou modelo inválido. Parâmetros: message."""


class InvalidInputError(ParserError):
    """Texto de entrada que não pode ser enviado. Parâmetros: message."""


class ModelRefusedError(ParserError):
    """O modelo recusou o pedido. Parâmetros: message."""


class ExtractionError(ParserError):
    """O modelo não produziu uma saída válida. Parâmetros: message."""


class ModelInvocationError(ParserError):
    """Falha de rede, autenticação ou provedor. Parâmetros: message."""


def guarded[**P, R](
    failure: type[ParserError] = ParserError,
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
            except ParserError as error:
                _report(logger, error)
                raise
            except Exception as error:
                wrapped = failure(f"Falha inesperada em {function.__qualname__} ({type(error).__name__})")
                wrapped.__cause__ = error
                _report(logger, wrapped)
                raise wrapped from error

        return wrapper

    return decorate


def _report(logger: logging.Logger, error: ParserError) -> None:
    """Registra error uma vez. logger: destino; error: falha a registrar."""
    if error.logged:
        logger.debug("propagando %s", type(error).__name__)
        return
    error.logged = True
    trace = error if logger.isEnabledFor(logging.DEBUG) else None
    logger.error("%s: %s", type(error).__name__, error, exc_info=trace)


if __name__ == "__main__":
    records: list[logging.LogRecord] = []
    handler = logging.Handler()
    handler.emit = records.append
    logging.getLogger(LOGGER_NAME).addHandler(handler)

    @guarded(ExtractionError)
    def inner() -> None:
        """Falha de propósito."""
        raise ValueError("quebrou")

    @guarded()
    def outer() -> None:
        """Repassa a falha de inner."""
        inner()

    try:
        outer()
    except ExtractionError as error:
        assert isinstance(error.__cause__, ValueError)
    else:
        raise AssertionError("a falha deveria chegar como ExtractionError")
    assert len([record for record in records if record.levelno == logging.ERROR]) == 1
    print("errors: ok")
