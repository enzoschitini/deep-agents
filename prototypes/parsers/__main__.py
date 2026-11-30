"""Ponto de entrada: python -m prototypes.parsers "texto"."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

from prototypes.parsers.cli import ParserCli
from prototypes.parsers.errors import ParserError, guarded
from prototypes.parsers.tasks.comment_analysis.task import COMMENT_ANALYSIS


@guarded()
def prepare_environment() -> None:
    """Carrega o .env da raiz e põe stdout e stderr em UTF-8."""
    load_dotenv(ROOT / ".env")
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


@guarded()
def main(argv: list[str]) -> int:
    """Roda a análise de comentários com os argumentos argv e devolve o código de saída."""
    try:
        prepare_environment()
        return ParserCli(COMMENT_ANALYSIS).run(argv)
    except ParserError:
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
