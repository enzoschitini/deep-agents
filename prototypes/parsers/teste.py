"""Teste do fluxo completo do parser, do terminal ao JSON.

Como testar, na raiz do repositório:
    uv run python prototypes/parsers/teste.py --offline        sem API: sucesso e falhas
    uv run python prototypes/parsers/teste.py                  modelo real, texto de exemplo
    uv run python prototypes/parsers/teste.py "seu texto"      modelo real, o seu texto

Os comandos com modelo real usam a chave do .env e têm custo.
--log-level DEBUG|INFO|WARNING|ERROR muda o que aparece nos logs.
Esperado com --offline: "10 de 10 cenários passaram". As linhas ERROR são esperadas.
"""

import os
import sys
from dataclasses import dataclass
from io import StringIO
from pathlib import Path

from langchain_core.messages import AIMessage

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from deep_agents.harness.model.llm_gateway import LLMGateway
from prototypes.parsers.__main__ import main as run_application
from prototypes.parsers.agent_engine import AgentEngine
from prototypes.parsers.cli import ParserCli
from prototypes.parsers.errors import ParserError, guarded
from prototypes.parsers.factory import build_parser
from prototypes.parsers.fakes import ScriptedModel, refusal_reply, tool_reply, truncated_reply
from prototypes.parsers.parser import Parser
from prototypes.parsers.settings import LOG_LEVEL_VARIABLE, ParserSettings
from prototypes.parsers.task import ParsingTask
from prototypes.parsers.tasks.comment_analysis.task import COMMENT_ANALYSIS

OFFLINE_FLAG = "--offline"
LOG_FLAG = "--log-level"
SCHEMA_NAME = COMMENT_ANALYSIS.schema.__name__

VALID_ANALYSIS = {
    "sentimento_geral": "misto",
    "score_sentimento": 0.1,
    "confianca": 0.9,
    "emocoes": ["frustração"],
    "intencao": "reclamacao",
    "pontos_levantados": [
        {"ponto": "entrega atrasada", "aspecto": "entrega", "sentimento": "negativo", "trecho": "atrasou"}
    ],
    "urgencia": "media",
    "risco_churn": False,
    "precisa_resposta": True,
    "idioma": "pt",
    "resumo": "A entrega atrasou.",
}


@dataclass(frozen=True)
class Scenario:
    """Uma situação do fluxo e o que se espera dela.

    Parâmetros:
        name: descrição exibida no resultado.
        arguments: argumentos passados à linha de comando.
        replies: roteiro do modelo falso.
        expected_code: código de saída esperado.
        expected_calls: número esperado de chamadas ao modelo.
    """

    name: str
    arguments: tuple[str, ...]
    replies: tuple
    expected_code: int
    expected_calls: int


@guarded()
def offline_scenarios() -> list[Scenario]:
    """Lista o caminho de sucesso e cada caminho de falha."""
    text = ("A entrega atrasou.",)
    valid = tool_reply(SCHEMA_NAME, VALID_ANALYSIS)
    invalid = tool_reply(SCHEMA_NAME, {**VALID_ANALYSIS, "score_sentimento": 10})
    plain = AIMessage(content="texto solto")
    return [
        Scenario("sucesso", text, (valid,), 0, 1),
        Scenario("saída inválida corrigida na segunda tentativa", text, (invalid, valid), 0, 2),
        Scenario("texto em branco", ("   ",), (valid,), 2, 0),
        Scenario("texto grande demais", ("x" * 20_001,), (valid,), 2, 0),
        Scenario("modelo mal informado", (*text, "--model", "semprovedor"), (valid,), 3, 0),
        Scenario("recusa do modelo", text, (refusal_reply("não posso"),), 4, 1),
        Scenario("saída sempre inválida", text, (invalid,), 5, 3),
        Scenario("resposta cortada", text, (truncated_reply(SCHEMA_NAME),), 5, 3),
        Scenario("resposta em texto puro", text, (plain,), 5, 3),
        Scenario("falha de rede", text, (ConnectionError("sem rede"),), 6, 1),
    ]


class FlowTest:
    """Executa o fluxo completo com o modelo real ou com um modelo falso.

    Parâmetros:
        log_level: nível de log usado nos cenários sem API.
    """

    @guarded()
    def __init__(self, log_level: str = "ERROR") -> None:
        """Guarda o nível de log."""
        self._log_level = log_level

    @guarded()
    def run_real(self, argv: list[str]) -> int:
        """Roda a aplicação com o modelo real; sem nível escolhido, mostra os logs INFO."""
        chosen = any(item.startswith(LOG_FLAG) for item in argv) or LOG_LEVEL_VARIABLE in os.environ
        arguments = argv if chosen else [*argv, LOG_FLAG, "INFO"]
        code = run_application(arguments)
        print(f"\nfluxo real terminou com código {code}", file=sys.stderr)
        return code

    @guarded()
    def run_offline(self) -> int:
        """Roda todos os cenários sem API e devolve 0 se todos passarem."""
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
        scenarios = offline_scenarios()
        passed = sum(self._run_scenario(scenario) for scenario in scenarios)
        print(f"\n{passed} de {len(scenarios)} cenários passaram", flush=True)
        return 0 if passed == len(scenarios) else 1

    @guarded()
    def _run_scenario(self, scenario: Scenario) -> bool:
        """Executa scenario e informa se o resultado foi o esperado."""
        model = ScriptedModel(replies=list(scenario.replies))

        @guarded()
        def build_offline(task: ParsingTask, settings: ParserSettings) -> Parser:
            """Monta o parser real trocando apenas o modelo pelo falso."""
            gateway = LLMGateway(settings.model, model=model)
            return build_parser(task, settings, engine=AgentEngine(gateway, settings.max_attempts))

        output = StringIO()
        cli = ParserCli(COMMENT_ANALYSIS, build_offline, output)
        code = cli.run([*scenario.arguments, LOG_FLAG, self._log_level])
        passed = code == scenario.expected_code and model.calls == scenario.expected_calls
        if passed and code == 0:
            COMMENT_ANALYSIS.schema.model_validate_json(output.getvalue())
        status = "PASSOU" if passed else "FALHOU"
        print(
            f"[{status}] {scenario.name}: código {code} (esperado {scenario.expected_code}), "
            f"chamadas {model.calls} (esperado {scenario.expected_calls})",
            flush=True,
        )
        return passed


@guarded()
def offline_log_level(argv: list[str]) -> str:
    """Devolve o nível informado em argv ou ERROR."""
    if LOG_FLAG in argv[:-1]:
        return argv[argv.index(LOG_FLAG) + 1]
    return "ERROR"


@guarded()
def main(argv: list[str]) -> int:
    """Escolhe entre o fluxo real e os cenários sem API conforme argv."""
    try:
        if OFFLINE_FLAG not in argv:
            return FlowTest().run_real(argv)
        return FlowTest(offline_log_level(argv)).run_offline()
    except ParserError:
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
