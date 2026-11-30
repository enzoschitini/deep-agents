"""Fluxo de um parsing: validar, montar a mensagem, extrair e conferir.

Como testar, na raiz do repositório (sem API):
    uv run python prototypes/parsers/parser.py

Confere: saída válida vira objeto; saída fora do schema é rejeitada.
Esperado na última linha: "parser: ok". As mensagens de erro antes dela são provocadas pelo teste.
"""

import logging
import time

from pydantic import BaseModel, ValidationError

from prototypes.parsers.engine import ExtractionEngine
from prototypes.parsers.errors import LOGGER_NAME, ExtractionError, guarded
from prototypes.parsers.input_validator import InputValidator
from prototypes.parsers.task import ParsingTask

logger = logging.getLogger(f"{LOGGER_NAME}.Parser")


class Parser[T: BaseModel]:
    """Transforma um texto no objeto descrito por uma tarefa.

    Parâmetros:
        task: o que extrair.
        engine: quem executa a extração.
        validator: regras do texto de entrada.
    """

    @guarded()
    def __init__(self, task: ParsingTask[T], engine: ExtractionEngine, validator: InputValidator) -> None:
        """Guarda as dependências."""
        self._task = task
        self._engine = engine
        self._validator = validator

    @guarded()
    def parse(self, text: str) -> T:
        """Devolve o objeto validado extraído de text."""
        started = time.perf_counter()
        valid_text = self._validator.validate(text)
        logger.info("início: tarefa=%s caracteres=%d", self._task.name, len(valid_text))
        message = self._task.render(valid_text)
        result = self._check_output(self._engine.extract(self._task, message))
        logger.info("fim: tarefa=%s duração=%.2fs", self._task.name, time.perf_counter() - started)
        return result

    @guarded(ExtractionError)
    def _check_output(self, raw: object) -> T:
        """Valida raw contra o schema da tarefa."""
        try:
            return self._task.schema.model_validate(raw)
        except ValidationError as error:
            fields = sorted({".".join(map(str, item["loc"])) or "(raiz)" for item in error.errors()})
            raise ExtractionError(f"a saída não segue o schema nos campos: {', '.join(fields)}") from error


if __name__ == "__main__":
    from prototypes.parsers.fakes import FixedEngine

    class Contact(BaseModel):
        """Contato de uma pessoa."""

        name: str

    task = ParsingTask("contact", Contact, "Extraia o contato.", "Contato: {text}")
    engine = FixedEngine(result={"name": "Ana"})
    assert Parser(task, engine, InputValidator(100)).parse("Ana").name == "Ana"
    assert engine.calls == [(task, "Contato: Ana")]
    try:
        Parser(task, FixedEngine(result={"nome": "Ana"}), InputValidator(100)).parse("Ana")
    except ExtractionError as error:
        assert "name" in str(error)
        print("parser: ok")
    else:
        raise AssertionError("saída fora do schema deveria ser rejeitada")
