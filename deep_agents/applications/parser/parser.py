"""Texto, prompt de sistema, schema e configuração entram; um dict JSON sai.

Como testar, na raiz do repositório (sem API):
    uv run python deep_agents/applications/parser/parser.py

Confere: sucesso, correção na 2ª tentativa, limite de 3, recusa, rede e entrada inválida.
Esperado na última linha: "parser: ok". As mensagens de erro antes dela são provocadas pelo teste.
"""

import logging
from dataclasses import dataclass

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware, ModelRefusalMiddleware
from langchain.agents.middleware.model_call_limit import ModelCallLimitExceededError
from langchain.agents.structured_output import StructuredOutputError, ToolStrategy
from langchain_core.exceptions import ModelRefusalError
from pydantic import BaseModel

from deep_agents.harness.model.llm_gateway import LLMGateway
from deep_agents.harness.model.metrics import RunReport
from deep_agents.harness.model.model_config import ModelConfig
from deep_agents.applications.parser.errors import (
    LOGGER_NAME,
    ConfigurationError,
    ExtractionError,
    InvalidInputError,
    ModelInvocationError,
    ModelRefusedError,
    guarded,
)

logger = logging.getLogger(f"{LOGGER_NAME}.TextParser")


@dataclass(frozen=True)
class ParserConfig:
    """Ajustes do parser.

    Parâmetros:
        model: "provedor:modelo".
        temperature: temperatura do modelo; None usa a do provedor.
        max_tokens: máximo de tokens da resposta.
        timeout: segundos por chamada.
        max_retries: tentativas de rede do provedor.
        max_attempts: máximo de respostas do modelo por texto.
        max_input_chars: tamanho máximo do texto de entrada.
    """

    model: str = "openai:gpt-6.1-sol"
    temperature: float | None = None
    max_tokens: int = 1024
    timeout: int = 60
    max_retries: int = 2
    max_attempts: int = 3
    max_input_chars: int = 20_000

    @guarded(ConfigurationError)
    def __post_init__(self) -> None:
        """Confere os limites e o modelo."""
        for name in ("max_tokens", "timeout", "max_attempts", "max_input_chars"):
            if getattr(self, name) < 1:
                raise ConfigurationError(f"{name} deve ser positivo")
        self.model_config()

    @guarded(ConfigurationError)
    def model_config(self) -> ModelConfig:
        """Devolve o ModelConfig do harness para este modelo."""
        try:
            return ModelConfig.from_spec(
                self.model,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                timeout=self.timeout,
                max_retries=self.max_retries,
            )
        except ValueError as error:
            raise ConfigurationError(str(error)) from error


class TextParser:
    """Transforma um texto em um dict que segue um schema.

    Parâmetros:
        config: ajustes; sem valor, os padrões de ParserConfig.
        model: modelo de chat já pronto (testes); sem valor, é criado pelo provedor.
    """

    @guarded(ConfigurationError)
    def __init__(self, config: ParserConfig | None = None, *, model: object = None) -> None:
        """Cria o gateway do modelo e o cache de agentes."""
        self._config = config or ParserConfig()
        self._gateway = LLMGateway(self._config.model_config(), model=model)
        self._agents: dict[tuple[str, type[BaseModel]], object] = {}
        self.last_report: RunReport | None = None

    @guarded()
    def parse(self, text: str, system_prompt: str, schema: type[BaseModel]) -> dict:
        """Extrai de text o que schema descreve, seguindo system_prompt, e devolve o JSON como dict."""
        self._check_text(text)
        logger.info("início: schema=%s caracteres=%d", schema.__name__, len(text))
        result = self._invoke(self._agent_for(system_prompt, schema), text, schema.__name__)
        return result.model_dump(mode="json")

    @guarded(InvalidInputError)
    def _check_text(self, text: str) -> None:
        """Levanta InvalidInputError se text estiver vazio ou passar do limite."""
        if not isinstance(text, str) or not text.strip():
            raise InvalidInputError("o texto está vazio ou não é uma string")
        if len(text) > self._config.max_input_chars:
            raise InvalidInputError(f"o texto passa de {self._config.max_input_chars} caracteres")

    @guarded(ConfigurationError)
    def _agent_for(self, system_prompt: str, schema: type[BaseModel]) -> object:
        """Devolve o agente de (system_prompt, schema), criando-o na primeira vez."""
        key = (system_prompt, schema)
        if key not in self._agents:
            if not system_prompt.strip():
                raise ConfigurationError("o prompt de sistema está vazio")
            if not (isinstance(schema, type) and issubclass(schema, BaseModel)):
                raise ConfigurationError("o schema deve ser uma classe BaseModel")
            try:
                self._agents[key] = create_agent(
                    model=self._gateway.build(),
                    system_prompt=system_prompt,
                    response_format=ToolStrategy(schema, handle_errors=self._retry_message),
                    middleware=[
                        ModelCallLimitMiddleware(run_limit=self._config.max_attempts, exit_behavior="error"),
                        ModelRefusalMiddleware(),
                    ],
                )
            except Exception as error:
                raise ConfigurationError(f"não foi possível preparar o modelo {self._config.model}: {error}") from error
        return self._agents[key]

    @guarded(ModelInvocationError)
    def _invoke(self, agent: object, text: str, label: str) -> BaseModel:
        """Envia text ao agente e traduz o que o LangChain lançar."""
        report = None
        try:
            with self._gateway.tracked_run(label) as (report, handlers):
                state = agent.invoke(
                    {"messages": [{"role": "user", "content": text}]},
                    config={"callbacks": handlers},
                )
        except ModelRefusalError as error:
            raise ModelRefusedError("o modelo recusou o pedido") from error
        except ModelCallLimitExceededError as error:
            raise ExtractionError(f"nenhuma saída válida em {self._config.max_attempts} tentativas") from error
        except StructuredOutputError as error:
            raise ExtractionError("saída estruturada inválida") from error
        except Exception as error:
            raise ModelInvocationError(f"falha ao chamar o modelo ({type(error).__name__})") from error
        finally:
            self._log_usage(report)
        result = state.get("structured_response")
        if result is None:
            raise ExtractionError("o modelo terminou sem resposta estruturada")
        return result

    @guarded(ExtractionError)
    def _retry_message(self, error: Exception) -> str:
        """Registra a saída inválida e devolve ao modelo o pedido de correção."""
        logger.warning("saída inválida do modelo (%s)", type(error).__name__)
        logger.debug("detalhe da saída inválida: %s", error)
        return f"Error: {error}\n Please fix your mistakes."

    @guarded()
    def _log_usage(self, report: RunReport | None) -> None:
        """Guarda report em last_report e registra chamadas, tokens e tempo."""
        self.last_report = report
        if report is None:
            return
        logger.info(
            "modelo=%s chamadas=%d tokens_entrada=%d tokens_saida=%d tempo=%.2fs",
            self._config.model,
            report.n_calls,
            report.input_tokens,
            report.output_tokens,
            report.wall_time_s or 0.0,
        )


if __name__ == "__main__":
    from deep_agents.applications.parser.errors import ParserError
    from deep_agents.applications.parser.test.fakes import ScriptedModel, refusal_reply, tool_reply, truncated_reply

    class Contact(BaseModel):
        """Contato de uma pessoa."""

        name: str

    prompt = "Extraia o contato."

    def build(replies: list) -> tuple[TextParser, ScriptedModel]:
        """Monta um parser com um modelo de roteiro."""
        model = ScriptedModel(replies=replies)
        return TextParser(ParserConfig(model="openai:falso"), model=model), model

    parser, model = build([tool_reply("Contact", {}), tool_reply("Contact", {"name": "Ana"})])
    assert parser.parse("Ana", prompt, Contact) == {"name": "Ana"}
    assert model.calls == 2
    cases = [
        ("Ana", [tool_reply("Contact", {})], ExtractionError, 3),
        ("Ana", [truncated_reply("Contact")], ExtractionError, 3),
        ("Ana", [refusal_reply("não posso")], ModelRefusedError, 1),
        ("Ana", [ConnectionError("sem rede")], ModelInvocationError, 1),
        ("   ", [tool_reply("Contact", {"name": "Ana"})], InvalidInputError, 0),
        ("x" * 20_001, [tool_reply("Contact", {"name": "Ana"})], InvalidInputError, 0),
    ]
    for text, replies, expected, calls in cases:
        parser, model = build(replies)
        try:
            parser.parse(text, prompt, Contact)
        except ParserError as error:
            assert type(error) is expected, (expected, error)
            assert model.calls == calls, (expected, model.calls)
        else:
            raise AssertionError(f"deveria levantar {expected.__name__}")
    try:
        ParserConfig(model="semprovedor")
    except ConfigurationError:
        print("parser: ok")
    else:
        raise AssertionError("modelo sem provedor deveria ser rejeitado")
