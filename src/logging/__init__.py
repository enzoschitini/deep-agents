"""Módulo de logs: linha colorida por nível, nível pela variável DEEP_AGENTS_LOG_LEVEL e capa de início.

Uso num ponto de entrada:
    from src.logging import Banner, LogManager

    logs = LogManager()
    level = logs.setup()
    logs.show_banner(Banner("Deep Agents API", version="0.1.0", details={"logs": level}))
"""

from src.logging.banner import Banner
from src.logging.console_handler import HANDLER_NAME, ConsoleHandler
from src.logging.errors import LoggingSetupError
from src.logging.manager import ENV_VAR, LogManager
from src.logging.theme import DEFAULT_THEME, LevelStyle, LogTheme

__all__ = [
    "DEFAULT_THEME",
    "ENV_VAR",
    "HANDLER_NAME",
    "Banner",
    "ConsoleHandler",
    "LevelStyle",
    "LogManager",
    "LogTheme",
    "LoggingSetupError",
]
