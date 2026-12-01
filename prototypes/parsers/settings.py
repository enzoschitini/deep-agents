"""Ajustes de uma execução do parser.

Como testar, na raiz do repositório (sem API):
    uv run python prototypes/parsers/settings.py

Confere: escolha do modelo, precedência do nível de log e valores inválidos.
Esperado na última linha: "settings: ok". As mensagens de erro antes dela são provocadas pelo teste.
"""

import os
from dataclasses import dataclass, field

from deep_agents.harness.model.model_config import ModelConfig
from prototypes.parsers.errors import ConfigurationError, guarded
from prototypes.parsers.logging_setup import LOG_LEVELS

DEFAULT_MODEL_SPEC = "openai:gpt-6.1-sol"
DEFAULT_MAX_TOKENS = 1024
DEFAULT_TIMEOUT_SECONDS = 60
DEFAULT_MAX_RETRIES = 2
DEFAULT_LOG_LEVEL = "WARNING"
LOG_LEVEL_VARIABLE = "PARSER_LOG_LEVEL"


@guarded(ConfigurationError)
def _model_config(
    spec: str = DEFAULT_MODEL_SPEC,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> ModelConfig:
    """Cria o ModelConfig de spec com os limites padrão do parser."""
    try:
        return ModelConfig.from_spec(
            spec,
            temperature=temperature,
            max_tokens=DEFAULT_MAX_TOKENS if max_tokens is None else max_tokens,
            timeout=DEFAULT_TIMEOUT_SECONDS,
            max_retries=DEFAULT_MAX_RETRIES,
        )
    except ValueError as error:
        raise ConfigurationError(str(error)) from error


@dataclass(frozen=True)
class ParserSettings:
    """Ajustes de uma execução.

    Parâmetros:
        model: provedor, modelo e parâmetros da chamada.
        max_attempts: máximo de respostas do modelo por texto.
        max_input_chars: tamanho máximo do texto de entrada.
        log_level: DEBUG, INFO, WARNING ou ERROR.
    """

    model: ModelConfig = field(default_factory=_model_config)
    max_attempts: int = 3
    max_input_chars: int = 20_000
    log_level: str = DEFAULT_LOG_LEVEL

    @guarded(ConfigurationError)
    def __post_init__(self) -> None:
        """Confere os limites e o nível de log."""
        if self.max_attempts < 1:
            raise ConfigurationError("max_attempts deve ser positivo")
        if self.max_input_chars < 1:
            raise ConfigurationError("max_input_chars deve ser positivo")
        if self.model.max_tokens is not None and self.model.max_tokens < 1:
            raise ConfigurationError("max_tokens deve ser positivo")
        if self.log_level not in LOG_LEVELS:
            raise ConfigurationError(
                f"nível de log inválido: {self.log_level!r} (use {', '.join(LOG_LEVELS)})"
            )

    @classmethod
    @guarded(ConfigurationError)
    def build(
        cls,
        model_spec: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        log_level: str | None = None,
    ) -> "ParserSettings":
        """Aplica as escolhas sobre os padrões; log_level vale mais que PARSER_LOG_LEVEL."""
        level = log_level or os.environ.get(LOG_LEVEL_VARIABLE) or DEFAULT_LOG_LEVEL
        model = _model_config(
            DEFAULT_MODEL_SPEC if model_spec is None else model_spec, temperature, max_tokens
        )
        return cls(model=model, log_level=level.upper())


if __name__ == "__main__":
    os.environ[LOG_LEVEL_VARIABLE] = "debug"
    assert ParserSettings.build().log_level == "DEBUG"
    assert ParserSettings.build(log_level="info").log_level == "INFO"
    chosen = ParserSettings.build(model_spec="anthropic:claude-sonnet-5-5", max_tokens=2048)
    assert (chosen.model.provider, chosen.model.max_tokens, chosen.model.timeout) == ("anthropic", 2048, 60)
    for options in ({"model_spec": "semprovedor"}, {"log_level": "tudo"}, {"max_tokens": 0}):
        try:
            ParserSettings.build(**options)
        except ConfigurationError:
            continue
        raise AssertionError(f"{options} deveria ser rejeitado")
    print("settings: ok")
