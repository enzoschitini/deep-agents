"""Interface de linha de comando do parser.

Como testar, na raiz do repositório (sem API):
    uv run python prototypes/parsers/cli.py

Confere: sucesso, texto em branco e modelo mal informado devolvem 0, 2 e 3.
Esperado na última linha: "cli: ok". As mensagens de erro antes dela são provocadas pelo teste.
"""

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from typing import TextIO

from pydantic import BaseModel

from prototypes.parsers.errors import (
    ConfigurationError,
    ExtractionError,
    InvalidInputError,
    ModelInvocationError,
    ModelRefusedError,
    ParserError,
    guarded,
)
from prototypes.parsers.factory import build_parser
from prototypes.parsers.logging_setup import configure_logging
from prototypes.parsers.parser import Parser
from prototypes.parsers.settings import ParserSettings
from prototypes.parsers.task import ParsingTask

EXIT_CODES: dict[type[ParserError], int] = {
    InvalidInputError: 2,
    ConfigurationError: 3,
    ModelRefusedError: 4,
    ExtractionError: 5,
    ModelInvocationError: 6,
}

SAMPLE_TEXT = (
    "Comprei o fone na Black Friday. O som é incrível e a bateria dura o dia todo, "
    "mas a entrega atrasou uma semana e o suporte nunca respondeu meu e-mail. "
    "Se acontecer de novo, não compro mais com vocês."
)


class ParserCli:
    """Liga o terminal a um parser e escreve o JSON.

    Parâmetros:
        task: o que extrair.
        builder: função que monta o parser a partir da tarefa e dos ajustes.
        output: destino do JSON; sem valor, o stdout.
    """

    @guarded()
    def __init__(
        self,
        task: ParsingTask,
        builder: Callable[[ParsingTask, ParserSettings], Parser] = build_parser,
        output: TextIO | None = None,
    ) -> None:
        """Guarda as dependências."""
        self._task = task
        self._builder = builder
        self._output = output

    @guarded()
    def run(self, argv: Sequence[str]) -> int:
        """Executa um parsing com os argumentos argv e devolve o código de saída."""
        arguments = self._read_arguments(argv)
        try:
            settings = ParserSettings.build(
                model_spec=arguments.model,
                temperature=arguments.temperature,
                max_tokens=arguments.max_tokens,
                log_level=arguments.log_level,
            )
            configure_logging(settings.log_level)
            parser = self._builder(self._task, settings)
            self._write(parser.parse(" ".join(arguments.text) or SAMPLE_TEXT))
        except ParserError as error:
            return EXIT_CODES.get(type(error), 1)
        return 0

    @guarded()
    def _read_arguments(self, argv: Sequence[str]) -> argparse.Namespace:
        """Interpreta argv."""
        reader = argparse.ArgumentParser(
            prog="python -m prototypes.parsers",
            description="Analisa um texto e devolve um JSON.",
        )
        reader.add_argument("text", nargs="*", help="texto a analisar; sem ele, usa um exemplo")
        reader.add_argument("--model", help='modelo no formato "provedor:modelo"')
        reader.add_argument("--temperature", type=float, help="temperatura do modelo")
        reader.add_argument("--max-tokens", type=int, help="máximo de tokens da resposta")
        reader.add_argument("--log-level", help="DEBUG, INFO, WARNING ou ERROR")
        return reader.parse_args(list(argv))

    @guarded()
    def _write(self, result: BaseModel) -> None:
        """Escreve result como JSON indentado."""
        document = json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2)
        print(document, file=self._output or sys.stdout)


if __name__ == "__main__":
    from io import StringIO

    from prototypes.parsers.fakes import FixedEngine

    class Contact(BaseModel):
        """Contato de uma pessoa."""

        name: str

    task = ParsingTask("contact", Contact, "Extraia o contato.")
    buffer = StringIO()
    fake = FixedEngine(result={"name": "Ana"})
    cli = ParserCli(task, lambda chosen, settings: build_parser(chosen, settings, engine=fake), buffer)
    assert cli.run(["Ana"]) == 0
    assert json.loads(buffer.getvalue()) == {"name": "Ana"}
    assert cli.run(["   "]) == 2
    assert cli.run(["Ana", "--model", "semprovedor"]) == 3
    print("cli: ok")
