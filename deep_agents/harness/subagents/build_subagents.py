"""Monta os subagents do agente: para cada um, as tools (grupos da toolkit) que ele declarou."""
from collections.abc import Sequence
from typing import Any

from deep_agents.harness.subagents.base import SubagentDef
from deep_agents.harness.toolkit.build_toolkit import ToolkitBuilder


class SubagentBuilder:
    """Gestão dos subagents. Parâmetros: `definitions` (classes do agente) e `call_limit` (teto por tarefa)."""

    def __init__(self, definitions: Sequence[type[SubagentDef]], call_limit: int) -> None:
        self.definitions = tuple(definitions)
        self.call_limit = call_limit

    def build(self, model: Any, toolkit: ToolkitBuilder) -> list[dict[str, Any]]:
        """Specs prontos para o `subagents=` do agente. `model` é o do gateway. Cada subagent monta as tools que
        declarou (`SubagentDef.toolkit`) com os grupos e o canal lateral do `toolkit` recebido, então as fontes
        das buscas dele aparecem no painel de fontes. Grupo ou tool desconhecidos são erro."""
        specs = []
        for definition_class in self.definitions:
            definition = definition_class()
            tools = ToolkitBuilder(definition.toolkit, channel=toolkit.channel, groups=toolkit.groups).build()
            specs.append(definition.spec(model, tools, self.call_limit))
        return specs
