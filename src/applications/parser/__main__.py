"""Ponto de entrada: analisa um texto e escreve o JSON.

Como usar, na raiz do repositório (chama o modelo real, usa a chave do .env e tem custo):
    uv run python -m src.applications.parser "seu texto"
    uv run python -m src.applications.parser "seu texto" --log-level INFO
    uv run python -m src.applications.parser "seu texto" --model openai:gpt-6.1-sol --max-tokens 4096

Sem texto, analisa um exemplo. Para ver as opções, sem custo:
    uv run python -m src.applications.parser --help
"""

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

from src.applications.parser.errors import (
    ConfigurationError,
    ExtractionError,
    InvalidInputError,
    ModelInvocationError,
    ModelRefusedError,
    ParserError,
    guarded,
)
from src.applications.parser.parser import ParserConfig, TextParser
from src.applications.parser.tasks.comment_analysis import SYSTEM_PROMPT, AnaliseComentario
from src.logging import LoggingSetupError, LogManager

EXIT_CODES: dict[type[ParserError], int] = {
    InvalidInputError: 2,
    ConfigurationError: 3,
    ModelRefusedError: 4,
    ExtractionError: 5,
    ModelInvocationError: 6,
}

LOG_LEVEL_VARIABLE = "PARSER_LOG_LEVEL"

SAMPLE_TEXT = """Comprei o fone de ouvido na Black Friday, por R$ 289, achando que era uma boa oferta. O som é incrível: graves firmes, vozes limpas, e a bateria dura o dia todo de trabalho sem eu me preocupar. O cancelamento de ruído funciona muito bem no escritório e no metrô. O aplicativo, por outro lado, é confuso e travou duas vezes quando tentei atualizar o firmware, e o encaixe da almofada esquerda machuca depois de umas duas horas.

O problema maior foi a entrega. O prazo era de cinco dias e chegou em doze, sem nenhum aviso da loja. Abri um chamado no suporte no dia 3, mandei e-mail de novo no dia 7 e até agora, quase um mês depois, ninguém respondeu. Liguei duas vezes e caí em uma fila que desliga sozinha. Tive que descobrir pelo rastreio dos Correios que o pacote estava parado em um centro de distribuição.

Gosto do produto e recomendaria o fone para amigos, mas não a loja. Se acontecer de novo, não compro mais com vocês e vou pedir o estorno no cartão. Gostaria que alguém me retornasse e explicasse o que houve, e se possível enviasse uma almofada nova para o lado esquerdo.
"""


@guarded()
def read_arguments(argv: Sequence[str]) -> argparse.Namespace:
    """Interpreta argv."""
    reader = argparse.ArgumentParser(
        prog="python -m src.applications.parser",
        description="Analisa um texto e devolve um JSON.",
    )
    reader.add_argument("text", nargs="*", help="texto a analisar; sem ele, usa um exemplo")
    reader.add_argument("--model", help='modelo no formato "provedor:modelo"')
    reader.add_argument("--temperature", type=float, help="temperatura do modelo")
    reader.add_argument("--max-tokens", type=int, help="máximo de tokens da resposta")
    reader.add_argument("--log-level", help="DEBUG, INFO, WARNING ou ERROR")
    return reader.parse_args(list(argv))


@guarded(ConfigurationError)
def build_config(arguments: argparse.Namespace) -> ParserConfig:
    """Aplica as opções da linha de comando sobre os padrões de ParserConfig."""
    options = {
        "model": arguments.model,
        "temperature": arguments.temperature,
        "max_tokens": arguments.max_tokens,
    }
    return ParserConfig(**{name: value for name, value in options.items() if value is not None})


@guarded(ConfigurationError)
def configure_logging(level: str) -> str:
    """Liga os logs coloridos do projeto; DEEP_AGENTS_LOG_LEVEL vence level. level: DEBUG a CRITICAL."""
    try:
        return LogManager().setup(level)
    except LoggingSetupError as error:
        raise ConfigurationError(str(error)) from error


@guarded()
def run(argv: Sequence[str], model: object = None, output: TextIO | None = None) -> int:
    """Analisa o texto de argv e escreve o JSON em output; devolve o código de saída.

    model: modelo de chat pronto (testes); output: destino do JSON, por padrão o stdout.
    """
    arguments = read_arguments(argv)
    try:
        configure_logging(arguments.log_level or os.environ.get(LOG_LEVEL_VARIABLE) or "WARNING")
        parser = TextParser(build_config(arguments), model=model)
        result = parser.parse(" ".join(arguments.text) or SAMPLE_TEXT, SYSTEM_PROMPT, AnaliseComentario)
        print(json.dumps(result, ensure_ascii=False, indent=2), file=output or sys.stdout)
    except ParserError as error:
        return EXIT_CODES.get(type(error), 1)
    return 0


@guarded()
def main(argv: Sequence[str]) -> int:
    """Prepara o ambiente (.env e UTF-8) e executa run."""
    load_dotenv(ROOT / ".env")
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        return run(argv)
    except ParserError:
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
