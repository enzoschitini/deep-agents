"""Ponto único de configuração dos logs da aplicação.

Como testar, na raiz do repositório (sem custo, sem rede):
    uv run python src/logging/manager.py

Confere: sem variável vale WARNING; DEEP_AGENTS_LOG_LEVEL vence o nível do código; valor inválido
vira aviso e fallback; nível inválido no código é recusado; dois setup não duplicam linhas;
httpx continua em WARNING mesmo com DEBUG; avisos do Python (warnings.warn) saem como WARN, uma vez só.
Esperado: "manager: ok".
Sem environ, a variável vem do terminal ou, se não estiver lá, do .env da raiz.

Para ver capa e um log de cada nível com o nível da variável de ambiente:
    uv run python src/logging/manager.py --demo
"""

import logging
import os
import sys
import warnings
from collections.abc import Mapping
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from dotenv import load_dotenv  # noqa: E402
from rich.console import Console  # noqa: E402

from src.logging.banner import Banner  # noqa: E402
from src.logging.console_handler import HANDLER_NAME, ConsoleHandler  # noqa: E402
from src.logging.errors import LoggingSetupError  # noqa: E402
from src.logging.theme import DEFAULT_THEME, LogTheme  # noqa: E402

ENV_VAR = "DEEP_AGENTS_LOG_LEVEL"
DEFAULT_LEVEL = "WARNING"
LEVEL_NAMES = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
DOTENV_PATH = _ROOT / ".env"
QUIET_LOGGERS = {"httpx": "WARNING", "httpcore": "WARNING"}
WARNINGS_LOGGER = "warnings"

logger = logging.getLogger(__name__)


class LogManager:
    """Configura a saída de todos os logs e mostra a capa.

    Parâmetros:
        console: destino dos logs e da capa (padrão: stderr); theme: paleta;
        environ: onde ler DEEP_AGENTS_LOG_LEVEL (padrão: os.environ, completado pelo .env da raiz).
    """

    def __init__(self, console: Console | None = None, theme: LogTheme = DEFAULT_THEME,
                 environ: Mapping[str, str] | None = None) -> None:
        """Só guarda as dependências; não altera o logging do processo."""
        self._console = console if console is not None else Console(stderr=True)
        self._theme = theme
        self._environ = os.environ if environ is None else environ
        self._reads_dotenv = environ is None

    def setup(self, level: str | int = DEFAULT_LEVEL) -> str:
        """Instala o handler colorido na raiz e devolve o nome do nível em uso.

        level: nível pedido pelo código, usado quando a variável de ambiente não diz outro.
        """
        try:
            if self._reads_dotenv:
                load_dotenv(DOTENV_PATH, override=False)
            levelno, warning = self._resolve_level(level)
            self._install(ConsoleHandler(self._console, self._theme))
            self._capture_warnings()
            logging.getLogger().setLevel(levelno)
            for name, quiet in QUIET_LOGGERS.items():
                logging.getLogger(name).setLevel(max(levelno, self._parse_level(quiet)))
        except LoggingSetupError:
            raise
        except Exception as error:
            raise LoggingSetupError(f"failed to configure logging: {type(error).__name__}: {error}") from error
        if warning:
            logger.warning(warning)
        return logging.getLevelName(levelno)

    def show_banner(self, banner: Banner) -> None:
        """Escreve a capa no console dos logs; se falhar, registra o erro e a aplicação segue."""
        try:
            self._console.print(banner)
        except Exception as error:
            logger.error("failed to show the banner: %s: %s", type(error).__name__, error)

    def _resolve_level(self, level: str | int) -> tuple[int, str | None]:
        """Nível final e um aviso opcional: a variável de ambiente vence level; inválida, vale level."""
        code_level = self._parse_level(level)
        raw = str(self._environ.get(ENV_VAR, "")).strip()
        if not raw:
            return code_level, None
        try:
            return self._parse_level(raw), None
        except LoggingSetupError:
            accepted = ", ".join(LEVEL_NAMES[:-1]) + f" or {LEVEL_NAMES[-1]}"
            name = logging.getLevelName(code_level)
            return code_level, f"{ENV_VAR}={raw!r} ignored; use {accepted}. Using {name}."

    def _parse_level(self, value: str | int) -> int:
        """Número do nível value (nome sem diferença de maiúsculas ou inteiro >= 0)."""
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            return value
        if isinstance(value, str) and value.strip().upper() in LEVEL_NAMES:
            return logging.getLevelNamesMapping()[value.strip().upper()]
        raise LoggingSetupError(f"invalid log level: {value!r} (use {', '.join(LEVEL_NAMES)})")

    def _capture_warnings(self) -> None:
        """Desvia os avisos do Python (ex.: LangChainBetaWarning) para os logs, como WARN no logger "warnings".

        A mensagem sai como "Categoria: texto (arquivo:linha)"; com o nível em ERROR eles somem, como qualquer WARN.
        Chamar de novo não empilha desvios; um aviso com destino explícito (file=) segue o caminho original.
        """
        previous = warnings.showwarning
        if getattr(previous, "_deep_agents", False):
            return

        def show(message, category, filename, lineno, file=None, line=None) -> None:
            if file is not None:
                return previous(message, category, filename, lineno, file, line)
            try:
                origin = Path(filename).resolve().relative_to(_ROOT).as_posix()
            except (ValueError, OSError):
                origin = filename
            logging.getLogger(WARNINGS_LOGGER).warning("%s: %s  (%s:%d)", category.__name__, message, origin, lineno)

        show._deep_agents = True
        warnings.showwarning = show

    def _install(self, handler: ConsoleHandler) -> None:
        """Troca o handler do módulo na raiz por handler, sem mexer nos handlers de outros."""
        root = logging.getLogger()
        for existing in [current for current in root.handlers if current.get_name() == HANDLER_NAME]:
            root.removeHandler(existing)
            existing.close()
        root.addHandler(handler)


def _demo() -> None:
    """Capa e um log de cada nível, com o nível vindo da variável de ambiente."""
    logs = LogManager()
    level = logs.setup()
    logs.show_banner(Banner("Deep Agents", subtitle="logging module demo", version="0.1.0",
                            details={ENV_VAR: os.environ.get(ENV_VAR, "(not set)"), "active level": level}))
    sample = logging.getLogger("src.harness.runtime")
    sample.debug("prompt built with %d messages", 4)
    sample.info("agent ready: %s", "laura")
    sample.warning("slow response: %.1f s", 12.4)
    sample.error("failed to save the conversation")
    try:
        {}["thread_id"]
    except KeyError:
        sample.exception("unexpected error in the tool")
    sample.critical("database unavailable")


if __name__ == "__main__":
    if "--demo" in sys.argv[1:]:
        _demo()
        raise SystemExit(0)

    from io import StringIO

    def make(environ: Mapping[str, str]) -> tuple[LogManager, StringIO]:
        """LogManager que escreve num buffer, com o ambiente environ."""
        buffer = StringIO()
        return LogManager(console=Console(file=buffer, width=200), environ=environ), buffer

    manager, _ = make({})
    assert manager.setup() == "WARNING"
    assert manager.setup("INFO") == "INFO"
    manager, _ = make({ENV_VAR: " info "})
    assert manager.setup() == "INFO"
    assert manager.setup("ERROR") == "INFO"
    manager, buffer = make({ENV_VAR: "verboso"})
    assert manager.setup() == "WARNING"
    assert buffer.getvalue().count("ignored") == 1, buffer.getvalue()
    try:
        manager.setup("TUDO")
    except LoggingSetupError as error:
        assert "TUDO" in str(error)
    else:
        raise AssertionError("nível inválido no código deveria ser recusado")
    manager, buffer = make({ENV_VAR: "DEBUG"})
    manager.setup()
    manager.setup()
    logging.getLogger("src.qualquer").info("a single line")
    assert buffer.getvalue().count("a single line") == 1, buffer.getvalue()
    assert logging.getLogger("httpx").getEffectiveLevel() == logging.WARNING
    manager, _ = make({ENV_VAR: "ERROR"})
    manager.setup()
    assert logging.getLogger("httpx").getEffectiveLevel() == logging.ERROR
    manager, buffer = make({})
    manager.setup()
    manager.show_banner(Banner("Banner", colors=("no such color",)))
    assert "failed to show the banner" in buffer.getvalue(), buffer.getvalue()
    manager, buffer = make({})
    manager.setup()
    manager.setup()
    warnings.simplefilter("always")
    warnings.warn("class X is in beta", UserWarning)
    assert buffer.getvalue().count("UserWarning: class X is in beta") == 1, buffer.getvalue()
    assert "manager.py" in buffer.getvalue(), buffer.getvalue()
    print("manager: ok")
