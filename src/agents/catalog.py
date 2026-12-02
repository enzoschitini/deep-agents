"""Catálogo de agentes: o único lugar de `agents` que as interfaces consultam.

Agente novo: criar a pasta dele e acrescentar uma linha em `AGENTS`.
Teste (sem custo): `uv run --with pytest python -m pytest tests/test_agents.py -k agent`.
"""

from collections.abc import Callable

from deep_agents.agents.laura import agent as laura
from deep_agents.harness.spec import AgentSpec, reject

DEFAULT_AGENT = "laura"
AGENTS: dict[str, Callable[[], AgentSpec]] = {"laura": laura.build_spec}


def load_agent(agent_id: str) -> AgentSpec:
    """Definição do agente `agent_id`. Levanta `AgentSpecError` se não existir ou for inválida."""
    factory = AGENTS.get(agent_id)
    if factory is None:
        reject(f"agente sconosciuto: {agent_id!r} (disponibili: {', '.join(sorted(AGENTS))})")
    spec = factory()
    if spec.id != agent_id:
        reject(f"l'agente {agent_id!r} dichiara un altro id: {spec.id!r}")
    return spec
