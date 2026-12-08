"""Handler que escreve cada log numa linha colorida no terminal; ERROR e CRIT ganham uma caixa de detalhes.

Como testar, na raiz do repositório (sem custo, sem rede):
    uv run python src/logging/console_handler.py

Confere: linha com hora, rótulo, origem e mensagem; colchetes saem literais; mensagem de várias
linhas fica recuada; erro vem numa caixa com tipo, local, causa e traceback; sem códigos de cor quando a saída não é terminal;
mensagem com argumentos errados não derruba quem logou.
Esperado: uma linha de demonstração por nível e, no fim, "console_handler: ok".
A mensagem "--- Logging error ---" antes dela é provocada pelo teste.
"""

import logging
import sys
import time
import traceback
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from rich.box import ROUNDED  # noqa: E402
from rich.console import Console, Group, RenderableType  # noqa: E402
from rich.padding import Padding  # noqa: E402
from rich.panel import Panel  # noqa: E402
from rich.table import Table  # noqa: E402
from rich.text import Text  # noqa: E402

from src.logging.theme import LevelStyle, LogTheme  # noqa: E402

HANDLER_NAME = "deep-agents-console"
LABEL_WIDTH = 5
SEPARATOR = "  "
BOX_LEVEL = logging.ERROR
INDENT = " " * (len("00:00:00.000") + len(SEPARATOR) + LABEL_WIDTH + len(SEPARATOR))


class ConsoleHandler(logging.Handler):
    """Escreve os logs no console com as cores do tema. console: destino; theme: paleta."""

    def __init__(self, console: Console, theme: LogTheme) -> None:
        """Guarda console e tema e se identifica pelo nome fixo, para ser trocado sem duplicar."""
        super().__init__()
        self.set_name(HANDLER_NAME)
        self._console = console
        self._theme = theme

    def emit(self, record: logging.LogRecord) -> None:
        """Monta e escreve o log de record; uma falha vai para handleError e a aplicação segue."""
        try:
            rendered = self._render(record)
            if isinstance(rendered, Text):
                self._console.print(rendered, soft_wrap=True)
            else:
                self._console.print(rendered, crop=False)
        except Exception:
            self.handleError(record)

    def _render(self, record: logging.LogRecord) -> RenderableType:
        """Linha de record; de ERROR para cima, seguida da caixa de detalhes."""
        style = self._theme.style_for(record.levelno)
        line = self._line(record, style)
        if record.levelno >= BOX_LEVEL:
            return Group(line, self._error_box(record, style))
        details = self._exception_text(record)
        if details is not None:
            return Group(line, Padding(details, (0, 0, 0, len(INDENT)), expand=False))
        return line

    def _line(self, record: logging.LogRecord, style: LevelStyle) -> Text:
        """Hora, rótulo do nível, logger de origem e mensagem; linhas extras recuadas."""
        clock = time.strftime("%H:%M:%S", time.localtime(record.created)) + f".{int(record.msecs):03d}"
        text = Text(no_wrap=True, overflow="ignore")
        text.append(clock, style=self._theme.time)
        text.append(SEPARATOR)
        text.append(f"{style.label:<{LABEL_WIDTH}}", style=style.badge)
        text.append(SEPARATOR)
        text.append(record.name, style=self._theme.origin)
        text.append(SEPARATOR)
        first, *rest = record.getMessage().splitlines() or [""]
        text.append(first, style=style.message)
        for line in rest:
            text.append("\n" + INDENT + line, style=style.message)
        return text

    def _error_box(self, record: logging.LogRecord, style: LevelStyle) -> Padding:
        """Caixa com o tipo e a mensagem da exceção, onde ela nasceu, onde foi registrada e o traceback."""
        error = record.exc_info[1] if record.exc_info and record.exc_info[0] is not None else None
        parts: list[RenderableType] = []
        grid = Table.grid(padding=(0, 2))
        grid.add_column(style=self._theme.origin, no_wrap=True)
        grid.add_column(style="grey74", overflow="fold")
        if error is not None:
            parts.append(Text(str(error) or repr(error), style=f"bold {style.message}"))
            frames = traceback.extract_tb(error.__traceback__) if error.__traceback__ else []
            if frames:
                origin = frames[-1]
                grid.add_row("raised at", f"{Path(origin.filename).name}:{origin.lineno} in {origin.name}")
                if origin.line:
                    grid.add_row("code", origin.line.strip())
            cause = error.__cause__ or error.__context__
            if cause is not None:
                grid.add_row("cause", f"{type(cause).__name__}: {cause}")
        grid.add_row("logged at", f"{record.filename}:{record.lineno} in {record.funcName}")
        grid.add_row("logger", record.name)
        grid.add_row("process", f"pid {record.process} · thread {record.threadName}")
        if parts:
            parts.append(Text())
        parts.append(grid)
        details = self._exception_text(record)
        if details is not None:
            parts.append(Text())
            parts.append(details)
        title = type(error).__name__ if error is not None else style.label
        panel = Panel(Group(*parts), title=Text(title, style=style.badge), title_align="left",
                      border_style=style.message.replace("bold", "").strip() or None,
                      box=ROUNDED, padding=(0, 1), expand=False)
        return Padding(panel, (0, 0, 0, len(INDENT)), expand=False)

    def _exception_text(self, record: logging.LogRecord) -> Text | None:
        """Traceback e pilha de record em cor discreta; None quando não há."""
        parts = []
        if record.exc_info and record.exc_info[0] is not None:
            parts.append("".join(traceback.format_exception(*record.exc_info)))
        elif record.exc_text:
            parts.append(record.exc_text)
        if record.stack_info:
            parts.append(record.stack_info)
        if not parts:
            return None
        return Text("\n".join(part.rstrip("\n") for part in parts), style=self._theme.traceback, overflow="fold")


if __name__ == "__main__":
    from io import StringIO

    from src.logging.theme import DEFAULT_THEME

    demo = logging.getLogger("demo.console_handler")
    demo.propagate = False
    demo.setLevel(logging.DEBUG)
    demo.addHandler(ConsoleHandler(Console(stderr=True), DEFAULT_THEME))
    demo.debug("internal detail, only with DEBUG")
    demo.info("agent ready at %s", "http://127.0.0.1:8000")
    demo.warning("slow response: %.1f s", 12.4)
    demo.error("failed to save the conversation [attempt 1]")
    demo.critical("database unavailable")
    demo.handlers.clear()

    buffer = StringIO()
    handler = ConsoleHandler(Console(file=buffer, width=60), DEFAULT_THEME)
    probe = logging.getLogger("teste.handler")
    probe.propagate = False
    probe.setLevel(logging.DEBUG)
    probe.addHandler(handler)
    probe.info("list [bold]%s[/bold]", "x")
    probe.warning("first\nsecond")
    try:
        1 / 0
    except ZeroDivisionError:
        probe.exception("calculation failed")
    probe.info("wrong arguments %s %s", "only one")
    output = buffer.getvalue()
    print(output)
    assert "INFO" in output and "teste.handler" in output, output
    assert "list [bold]x[/bold]" in output, output
    assert "\n" + INDENT + "second" in output, output
    assert "ZeroDivisionError" in output and "Traceback" in output, output
    assert "raised at" in output and "console_handler.py" in output, output
    assert "logged at" in output and "division by zero" in output, output
    try:
        int("x")
    except ValueError:
        probe.warning("warning with traceback", exc_info=True)
    assert INDENT + "Traceback" in buffer.getvalue(), buffer.getvalue()
    assert "\x1b[" not in output, output
    assert handler.get_name() == HANDLER_NAME
    print("console_handler: ok")
