"""Capa personalizável mostrada quando uma aplicação sobe, no estilo da CLI.

Como testar, na raiz do repositório (sem custo, sem rede):
    uv run python src/logging/banner.py

Confere: título grande em degradê (quebra em linhas no terminal estreito, vira texto simples
se não couber), versão, subtítulo e detalhes; cor inválida lança erro.
Esperado: a capa de exemplo e, no fim, "banner: ok".
"""

import sys
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from rich.align import Align  # noqa: E402
from rich.console import Console, ConsoleOptions, RenderableType  # noqa: E402
from rich.rule import Rule  # noqa: E402
from rich.style import Style  # noqa: E402
from rich.text import Text  # noqa: E402

from src.logging.font import big_title  # noqa: E402

GRADIENT = ("#00e5ff", "#00b8ff", "#3d8bff", "#7a6cff", "#a855f7", "#d946ef")
MUTED = "grey50"
VALUE_COLOR = "#c084fc"
DOT = "   •   "


@dataclass(frozen=True)
class Banner:
    """Conteúdo da capa; é desenhável direto com console.print.

    Parâmetros:
        title: nome da aplicação, em letras grandes; subtitle: frase curta; version: versão;
        details: pares rótulo → valor (endereço, agente, nível dos logs);
        art: arte ASCII livre no lugar das letras grandes; colors: degradê do título.
    """

    title: str
    subtitle: str = ""
    version: str = ""
    details: Mapping[str, str] = field(default_factory=dict)
    art: str = ""
    colors: tuple[str, ...] = GRADIENT

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> Iterator[RenderableType]:
        """Título em degradê, linha de informação, detalhes e uma linha fina, centralizados."""
        for color in self.colors:
            Style.parse(color)
        yield Text()
        yield Align.center(self._title(options.max_width))
        yield Text()
        yield Align.center(self._info())
        if self.details:
            yield Align.center(self._details())
        yield Text()
        yield Rule(style="grey23")

    def _title(self, width: int) -> Text:
        """Arte, ou o título em letras grandes que caiba em width, ou o título em texto simples."""
        rows = self.art.strip("\n").splitlines() if self.art.strip() else big_title(self.title, width - 2)
        if not rows:
            return Text(self.title.upper(), style=f"bold {self.colors[len(self.colors) // 2]}")
        widest = max(len(row) for row in rows)
        art = Text(no_wrap=True)
        for index, row in enumerate(rows):
            for column, char in enumerate(row):
                color = self.colors[min(column * len(self.colors) // widest, len(self.colors) - 1)]
                art.append(char, style=f"bold {color}")
            if index < len(rows) - 1:
                art.append("\n")
        return art

    def _info(self) -> Text:
        """Nome, versão e subtítulo numa linha."""
        info = Text(justify="center")
        info.append(self.title, style="bold white")
        if self.version:
            info.append(f"  v{self.version}", style=MUTED)
        if self.subtitle:
            info.append(DOT, style=MUTED)
            info.append(self.subtitle, style=MUTED)
        return info

    def _details(self) -> Text:
        """Detalhes como "rótulo valor", separados por pontos."""
        line = Text(justify="center")
        for index, (label, value) in enumerate(self.details.items()):
            if index:
                line.append(DOT, style=MUTED)
            line.append(f"{label} ", style=MUTED)
            line.append(str(value), style=f"bold {VALUE_COLOR}")
        return line


if __name__ == "__main__":
    from io import StringIO

    sample = Banner("Deep Agents", subtitle="local web interface", version="0.1.0",
                    details={"address": "http://127.0.0.1:8000", "agent": "laura", "logs": "WARNING"})
    Console().print(sample)
    for width, has_big_title in ((120, True), (60, True), (20, False)):
        buffer = StringIO()
        Console(file=buffer, width=width).print(sample)
        output = buffer.getvalue()
        assert ("██████╗" in output) == has_big_title, (width, output)
        for expected in ("v0.1.0", "local web interface", "address", "laura") if width >= 60 else ("v0.1.0",):
            assert expected in output.replace("\n", " "), (width, expected, output)
    buffer = StringIO()
    Console(file=buffer, width=80).print(Banner("Art", art="<< ART >>"))
    assert "<< ART >>" in buffer.getvalue()
    try:
        Console(file=StringIO()).print(Banner("X", colors=("no such color",)))
    except Exception:
        pass
    else:
        raise AssertionError("cor inválida deveria lançar erro")
    print("banner: ok")
