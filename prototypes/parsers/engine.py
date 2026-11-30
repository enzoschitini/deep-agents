"""Contrato de quem executa a extração.

Como testar, na raiz do repositório (sem API):
    uv run python prototypes/parsers/engine.py

Confere: o motor falso cumpre o contrato e um objeto qualquer não.
Esperado na última linha: "engine: ok".
"""

from typing import Protocol, runtime_checkable

from prototypes.parsers.task import ParsingTask


@runtime_checkable
class ExtractionEngine(Protocol):
    """Dada uma tarefa e uma mensagem, devolve o objeto extraído.

    Parâmetros:
        não há; cada implementação define o que recebe no construtor.
    """

    def extract(self, task: ParsingTask, message: str) -> object:
        """Extrai de message o que task descreve, ou levanta uma subclasse de ParserError."""
        ...


if __name__ == "__main__":
    from prototypes.parsers.fakes import FixedEngine

    assert isinstance(FixedEngine(), ExtractionEngine)
    assert not isinstance(object(), ExtractionEngine)
    print("engine: ok")
