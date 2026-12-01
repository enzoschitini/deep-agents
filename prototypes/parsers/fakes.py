"""Dublês para exercitar o parser sem rede nem chave de API.

Como testar, na raiz do repositório (sem API):
    uv run python prototypes/parsers/fakes.py

Confere: o motor e o modelo falsos respondem conforme o configurado.
Esperado na última linha: "fakes: ok".
"""

import itertools

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field

_ids = itertools.count(1)


class FixedEngine:
    """Motor que sempre devolve o mesmo resultado ou levanta o mesmo erro.

    Parâmetros:
        result: objeto devolvido por extract.
        error: exceção levantada por extract, se informada.
    """

    def __init__(self, result: object = None, error: Exception | None = None) -> None:
        """Guarda a resposta fixa e a lista de chamadas recebidas."""
        self.result = result
        self.error = error
        self.calls: list[tuple] = []

    def extract(self, task: object, message: str) -> object:
        """Registra a chamada e devolve result ou levanta error."""
        self.calls.append((task, message))
        if self.error is not None:
            raise self.error
        return self.result


class ScriptedModel(BaseChatModel):
    """Modelo de chat que responde na ordem do roteiro e repete o último item ao acabar.

    Parâmetros:
        replies: lista de AIMessage ou de exceções.
        calls: contador de chamadas recebidas.
    """

    replies: list = Field(default_factory=list)
    calls: int = 0

    @property
    def _llm_type(self) -> str:
        """Nome do tipo de modelo exigido pelo LangChain."""
        return "scripted"

    def bind_tools(self, tools: list, **kwargs: object) -> "ScriptedModel":
        """Aceita as tools sem usá-las."""
        return self

    def _generate(self, messages: list, stop: list | None = None, run_manager: object = None, **kwargs: object) -> ChatResult:
        """Devolve o próximo item do roteiro."""
        reply = self.replies[min(self.calls, len(self.replies) - 1)]
        self.calls += 1
        if isinstance(reply, Exception):
            raise reply
        message = reply.model_copy(update={"id": None}, deep=True)
        return ChatResult(generations=[ChatGeneration(message=message)])


def tool_reply(name: str, args: dict) -> AIMessage:
    """Resposta que chama a tool name com args."""
    call = {"name": name, "args": args, "id": f"call_{next(_ids)}", "type": "tool_call"}
    return AIMessage(content="", tool_calls=[call])


def truncated_reply(name: str) -> AIMessage:
    """Resposta cortada no meio dos argumentos da tool name."""
    call = {"name": name, "args": '{"a": "cort', "id": f"call_{next(_ids)}", "error": "cortado", "type": "invalid_tool_call"}
    return AIMessage(content="", invalid_tool_calls=[call])


def refusal_reply(reason: str) -> AIMessage:
    """Resposta com o bloco padrão de recusa."""
    return AIMessage(content=[{"type": "refusal", "refusal": reason}], response_metadata={"model_provider": "openai"})


if __name__ == "__main__":
    engine = FixedEngine(result=1)
    assert engine.extract("tarefa", "texto") == 1
    assert engine.calls == [("tarefa", "texto")]
    model = ScriptedModel(replies=[tool_reply("A", {}), AIMessage(content="fim")])
    assert model.invoke("a").tool_calls[0]["name"] == "A"
    assert model.invoke("b").content == "fim"
    assert model.invoke("c").content == "fim"
    assert model.calls == 3
    print("fakes: ok")
