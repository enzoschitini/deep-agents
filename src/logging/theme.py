"""Cores e rótulos de cada nível de log.

Como testar, na raiz do repositório (sem custo, sem rede):
    uv run python src/logging/theme.py

Confere: cor inválida é recusada com o nome do campo; nível 25 usa o estilo de INFO;
nível abaixo de DEBUG usa o estilo de DEBUG.
Esperado: "theme: ok".
"""

import logging
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from rich.style import Style  # noqa: E402
from rich.errors import StyleSyntaxError  # noqa: E402

from src.logging.errors import LoggingSetupError  # noqa: E402


@dataclass(frozen=True)
class LevelStyle:
    """Aparência de um nível.

    Parâmetros:
        label: texto do rótulo; badge: cor do ícone, do rótulo e da caixa de erro;
        message: estilo da mensagem; icon: símbolo antes do rótulo.
    """

    label: str
    badge: str
    message: str
    icon: str = "●"


@dataclass(frozen=True)
class LogTheme:
    """Paleta da linha de log. time, origin, traceback: estilos fixos; levels: estilo por número de nível."""

    levels: Mapping[int, LevelStyle]
    time: str = "grey35"
    origin: str = "grey46"
    traceback: str = "grey50"

    def __post_init__(self) -> None:
        """Valida todas as cores na criação, para o erro aparecer no início e não em cada log."""
        if not self.levels:
            raise LoggingSetupError("the theme needs at least one level in 'levels'")
        fields = {"time": self.time, "origin": self.origin, "traceback": self.traceback}
        for levelno, style in self.levels.items():
            fields[f"levels[{levelno}].badge"] = style.badge
            fields[f"levels[{levelno}].message"] = style.message
        for name, value in fields.items():
            try:
                Style.parse(value)
            except StyleSyntaxError as error:
                raise LoggingSetupError(f"invalid color in theme field {name}: {value!r} ({error})") from error

    def style_for(self, levelno: int) -> LevelStyle:
        """Estilo do nível levelno: o exato, senão o nível conhecido logo abaixo, senão o mais baixo."""
        if levelno in self.levels:
            return self.levels[levelno]
        lower = [known for known in self.levels if known < levelno]
        return self.levels[max(lower) if lower else min(self.levels)]


DEFAULT_THEME = LogTheme(
    levels={
        logging.DEBUG: LevelStyle("DEBUG", "grey50", "grey46", "·"),
        logging.INFO: LevelStyle("INFO", "bold #38bdf8", "grey70", "●"),
        logging.WARNING: LevelStyle("WARN", "bold #facc15", "#fde68a", "▲"),
        logging.ERROR: LevelStyle("ERROR", "bold #f87171", "#fca5a5", "✖"),
        logging.CRITICAL: LevelStyle("CRIT", "bold #d946ef", "bold #f0abfc", "◆"),
    },
    time="grey35",
    origin="grey50",
    traceback="grey50",
)


if __name__ == "__main__":
    from dataclasses import replace

    assert DEFAULT_THEME.style_for(logging.ERROR).label == "ERROR"
    assert DEFAULT_THEME.style_for(25).label == "INFO"
    assert DEFAULT_THEME.style_for(5).label == "DEBUG"
    assert replace(DEFAULT_THEME, origin="cyan").origin == "cyan"
    try:
        replace(DEFAULT_THEME, time="dark grey")
    except LoggingSetupError as error:
        assert "time" in str(error)
    else:
        raise AssertionError("cor inválida deveria ser recusada")
    print("theme: ok")
