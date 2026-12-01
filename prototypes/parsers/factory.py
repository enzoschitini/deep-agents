"""Ponto de montagem: o único lugar que escolhe as classes concretas.

Como testar, na raiz do repositório (sem API):
    uv run python prototypes/parsers/factory.py

Confere: monta o parser com o motor falso e com o motor padrão.
Esperado na última linha: "factory: ok".
"""

import logging

from pydantic import BaseModel

from deep_agents.harness.model.llm_gateway import LLMGateway
from prototypes.parsers.agent_engine import AgentEngine
from prototypes.parsers.engine import ExtractionEngine
from prototypes.parsers.errors import LOGGER_NAME, ConfigurationError, guarded
from prototypes.parsers.input_validator import InputValidator
from prototypes.parsers.parser import Parser
from prototypes.parsers.settings import ParserSettings
from prototypes.parsers.task import ParsingTask

logger = logging.getLogger(f"{LOGGER_NAME}.build_parser")


@guarded(ConfigurationError)
def build_parser[T: BaseModel](
    task: ParsingTask[T],
    settings: ParserSettings | None = None,
    *,
    engine: ExtractionEngine | None = None,
) -> Parser[T]:
    """Monta um Parser para task; sem engine, usa um AgentEngine com o modelo de settings."""
    chosen = settings if settings is not None else ParserSettings.build()
    if engine is None:
        engine = AgentEngine(LLMGateway(chosen.model), chosen.max_attempts)
        logger.info("parser montado: tarefa=%s modelo=%s", task.name, chosen.model.spec)
    return Parser(task, engine, InputValidator(chosen.max_input_chars))


if __name__ == "__main__":
    from prototypes.parsers.fakes import FixedEngine

    class Contact(BaseModel):
        """Contato de uma pessoa."""

        name: str

    task = ParsingTask("contact", Contact, "Extraia o contato.")
    parser = build_parser(task, engine=FixedEngine(result={"name": "Ana"}))
    assert parser.parse("Ana").name == "Ana"
    assert isinstance(build_parser(task), Parser)
    print("factory: ok")
