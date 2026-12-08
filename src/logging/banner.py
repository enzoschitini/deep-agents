"""Capa personalizável mostrada quando uma aplicação sobe.

Como testar, na raiz do repositório (sem custo, sem rede):
    uv run python src/logging/banner.py

Confere: título, versão, subtítulo, detalhes e arte aparecem no texto, com largura 40 e 120.
Esperado: a capa de exemplo e, no fim, "banner: ok".
"""

import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from rich.console import Group  # noqa: E402
from rich.rule import Rule  # noqa: E402
from rich.style import Style  # noqa: E402
from rich.table import Table  # noqa: E402
from rich.text import Text  # noqa: E402


@dataclass(frozen=True)
class Banner:
    """Conteúdo da capa.

    Parâmetros:
        title: nome da aplicação; subtitle: frase curta; version: versão mostrada após o título;
        details: pares rótulo → valor (endereço, agente, nível dos logs); art: arte ASCII livre;
        accent: cor do título, da arte e da borda.
    """

    title: str
    subtitle: str = ""
    version: str = ""
    details: Mapping[str, str] = field(default_factory=dict)
    art: str = ""
    accent: str = "#7a6cff"

    def render(self) -> Group:
        """Monta a capa (sem moldura, fechada por uma linha fina), sem imprimir; cor inválida em accent lança erro."""
        Style.parse(self.accent)
        parts: list = [Text()]
        if self.art.strip():
            parts.append(Text(self.art.strip("\n"), style=f"bold {self.accent}", no_wrap=True))
            parts.append(Text())
        heading = Text(self.title, style=f"bold {self.accent}")
        if self.version:
            heading.append(f"  v{self.version}", style="grey46")
        parts.append(heading)
        if self.subtitle:
            parts.append(Text(self.subtitle, style="grey58"))
        if self.details:
            grid = Table.grid(padding=(0, 2))
            grid.add_column(style="grey46", no_wrap=True)
            grid.add_column(style="grey74")
            for label, value in self.details.items():
                grid.add_row(Text(str(label)), Text(str(value)))
            parts.append(Text())
            parts.append(grid)
        parts.append(Rule(style="grey23"))
        return Group(*parts)


if __name__ == "__main__":
    from io import StringIO

    from rich.console import Console

    ART = r"""
 ___  ___  ___
|   \| __|| _ \
| |) | _| |  _/
|___/|___||_|
"""
    sample = Banner("Deep Agents API", subtitle="local web interface", version="0.1.0", art=ART,
                    details={"address": "http://127.0.0.1:8000", "agent": "laura", "logs": "WARNING"})
    Console().print(sample.render())
    for width in (40, 120):
        buffer = StringIO()
        Console(file=buffer, width=width).print(sample.render())
        output = buffer.getvalue()
        for expected in ("Deep Agents API", "v0.1.0", "local web interface", "address", "laura", "|___/"):
            assert expected in output, (width, expected, output)
    buffer = StringIO()
    Console(file=buffer, width=60).print(Banner("Title only").render())
    assert "Title only" in buffer.getvalue()
    print("banner: ok")
