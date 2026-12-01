"""Motor de extração com um agente LangChain de saída estruturada.

Como testar, na raiz do repositório (sem API):
    uv run python prototypes/parsers/agent_engine.py

Confere: correção na 2ª tentativa, limite de 3, resposta cortada, recusa e falha de rede.
Esperado na última linha: "agent_engine: ok". As mensagens de erro antes dela são provocadas pelo teste.
"""

import logging

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware, ModelRefusalMiddleware
from langchain.agents.middleware.model_call_limit import ModelCallLimitExceededError
from langchain.agents.structured_output import StructuredOutputError, ToolStrategy
from langchain_core.exceptions import ModelRefusalError

from deep_agents.harness.model.llm_gateway import LLMGateway
from deep_agents.harness.model.metrics import RunReport
from prototypes.parsers.errors import (
    LOGGER_NAME,
    ConfigurationError,
    ExtractionError,
    ModelInvocationError,
    ModelRefusedError,
    guarded,
)
from prototypes.parsers.task import ParsingTask

logger = logging.getLogger(f"{LOGGER_NAME}.AgentEngine")


class AgentEngine:
    """Executa a extração com um agente e traduz o que o LangChain lançar.

    Parâmetros:
        gateway: cria o modelo e coleta as métricas.
        max_attempts: máximo de respostas do modelo por extração.
    """

    @guarded(ConfigurationError)
    def __init__(self, gateway: LLMGateway, max_attempts: int = 3) -> None:
        """Guarda as dependências; max_attempts deve ser positivo."""
        if max_attempts < 1:
            raise ConfigurationError("max_attempts deve ser positivo")
        self._gateway = gateway
        self._max_attempts = max_attempts
        self._agents: dict = {}

    @guarded(ModelInvocationError)
    def extract(self, task: ParsingTask, message: str) -> object:
        """Envia message ao agente de task e devolve a resposta estruturada."""
        agent = self._agent_for(task)
        report = None
        try:
            with self._gateway.tracked_run(task.name) as (report, handlers):
                state = agent.invoke(
                    {"messages": [{"role": "user", "content": message}]},
                    config={"callbacks": handlers},
                )
        except ModelRefusalError as error:
            raise ModelRefusedError("o modelo recusou o pedido") from error
        except ModelCallLimitExceededError as error:
            raise ExtractionError(f"nenhuma saída válida em {self._max_attempts} tentativas") from error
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

    @guarded(ConfigurationError)
    def _agent_for(self, task: ParsingTask) -> object:
        """Devolve o agente de task, criando-o na primeira vez."""
        if task not in self._agents:
            try:
                self._agents[task] = create_agent(
                    model=self._gateway.build(),
                    system_prompt=task.system_prompt,
                    response_format=ToolStrategy(task.schema, handle_errors=self._retry_message),
                    middleware=[
                        ModelCallLimitMiddleware(run_limit=self._max_attempts, exit_behavior="error"),
                        ModelRefusalMiddleware(),
                    ],
                )
            except Exception as error:
                spec = self._gateway.config.spec
                raise ConfigurationError(f"não foi possível preparar o modelo {spec}: {error}") from error
        return self._agents[task]

    @guarded(ExtractionError)
    def _retry_message(self, error: Exception) -> str:
        """Registra a saída inválida e devolve ao modelo o pedido de correção."""
        logger.warning("saída inválida do modelo (%s)", type(error).__name__)
        logger.debug("detalhe da saída inválida: %s", error)
        return f"Error: {error}\n Please fix your mistakes."

    @guarded()
    def _log_usage(self, report: RunReport | None) -> None:
        """Registra chamadas, tokens e tempo de report."""
        if report is None:
            return
        logger.info(
            "modelo=%s chamadas=%d tokens_entrada=%d tokens_saida=%d tempo=%.2fs",
            self._gateway.config.spec,
            report.n_calls,
            report.input_tokens,
            report.output_tokens,
            report.wall_time_s or 0.0,
        )


if __name__ == "__main__":
    from pydantic import BaseModel

    from deep_agents.harness.model.model_config import ModelConfig
    from prototypes.parsers.errors import ParserError
    from prototypes.parsers.fakes import ScriptedModel, refusal_reply, tool_reply, truncated_reply

    class Contact(BaseModel):
        """Contato de uma pessoa."""

        name: str

    task = ParsingTask("contact", Contact, "Extraia o contato.")

    def build(replies: list) -> tuple[AgentEngine, ScriptedModel]:
        """Monta um motor com um modelo de roteiro."""
        model = ScriptedModel(replies=replies)
        gateway = LLMGateway(ModelConfig("openai", "falso"), model=model)
        return AgentEngine(gateway, max_attempts=3), model

    engine, model = build([tool_reply("Contact", {}), tool_reply("Contact", {"name": "Ana"})])
    assert engine.extract(task, "Ana").name == "Ana"
    assert model.calls == 2
    cases = [
        ([tool_reply("Contact", {})], ExtractionError, 3),
        ([truncated_reply("Contact")], ExtractionError, 3),
        ([refusal_reply("não posso")], ModelRefusedError, 1),
        ([ConnectionError("sem rede")], ModelInvocationError, 1),
    ]
    for replies, expected, calls in cases:
        engine, model = build(replies)
        try:
            engine.extract(task, "Ana")
        except ParserError as error:
            assert type(error) is expected, (expected, error)
            assert model.calls == calls, (expected, model.calls)
        else:
            raise AssertionError(f"deveria levantar {expected.__name__}")
    print("agent_engine: ok")
