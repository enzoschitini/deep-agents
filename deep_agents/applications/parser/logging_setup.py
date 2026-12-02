"""Configuração dos logs do parser.

Como testar, na raiz do repositório (sem API):
    uv run python deep_agents/applications/parser/logging_setup.py

Confere: reconfigurar não duplica linhas; nível desconhecido é rejeitado.
Esperado na última linha: "logging_setup: ok". As mensagens de erro antes dela são provocadas pelo teste.
"""

import logging
import sys

from deep_agents.applications.parser.errors import LOGGER_NAME, ConfigurationError, guarded

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
HANDLER_NAME = "parsers-stderr"


@guarded(ConfigurationError)
def configure_logging(level: str = "WARNING") -> logging.Logger:
    """Envia os logs do parser ao stderr. level: DEBUG, INFO, WARNING ou ERROR."""
    if level not in LOG_LEVELS:
        raise ConfigurationError(f"nível de log inválido: {level!r} (use {', '.join(LOG_LEVELS)})")
    logger = logging.getLogger(LOGGER_NAME)
    for existing in [handler for handler in logger.handlers if handler.get_name() == HANDLER_NAME]:
        logger.removeHandler(existing)
    handler = logging.StreamHandler(sys.stderr)
    handler.set_name(HANDLER_NAME)
    handler.setFormatter(logging.Formatter(LOG_FORMAT))
    logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    return logger


if __name__ == "__main__":
    configure_logging("ERROR")
    configured = configure_logging("INFO")
    assert len(configured.handlers) == 1
    assert configured.isEnabledFor(logging.INFO)
    assert not configured.isEnabledFor(logging.DEBUG)
    try:
        configure_logging("TUDO")
    except ConfigurationError:
        print("logging_setup: ok")
    else:
        raise AssertionError("nível desconhecido deveria ser rejeitado")
