"""Catálogo de agentes da API web: traduz as definições (`AgentSpec`) no JSON de `GET /api/agents[/<id>]`.

Só leitura e sem custo: nada aqui chama o modelo nem sobe um agente.
Teste (sem custo): `uv run --with pytest python -m pytest tests/test_agents_api.py`.
"""

from __future__ import annotations

import inspect
import logging
import re
from typing import Any

from deep_agents.agents.catalog import AGENTS, DEFAULT_AGENT, load_agent
from deep_agents.harness.spec import AgentSpec
from deep_agents.harness.toolkit.side_channel import SideChannel

logger = logging.getLogger(__name__)
_FRONT_MATTER = re.compile(r"\A---\s*\n(.*?)\n---", re.DOTALL)


def _display_name(spec: AgentSpec) -> str:
    return spec.name or spec.id.replace("-", " ").replace("_", " ").title()


def _summary(spec: AgentSpec) -> dict[str, Any]:
    return {"id": spec.id, "name": _display_name(spec), "description": spec.description, "model": spec.model.spec}


def _tools(spec: AgentSpec) -> list[dict[str, str]]:
    """Tools que o agente principal recebe: nome, grupo e o primeiro parágrafo da docstring."""
    found: list[dict[str, str]] = []
    factories = spec.group_factories()
    for group, options in spec.toolkit_config().items():
        factory = factories.get(group)
        if factory is None or not options.get("enabled", True):
            continue
        try:
            available = factory(SideChannel()).tools()
        except Exception:
            logger.exception("falha ao listar as tools do grupo %s", group)
            continue
        wanted = options.get("tools")
        for name, function in available.items():
            if wanted is None or name in wanted:
                doc = inspect.getdoc(function) or ""
                found.append({"name": name, "group": group, "description": " ".join(doc.split("\n\n")[0].split())})
    return found


def _skills(spec: AgentSpec) -> list[dict[str, str]]:
    """Skills da pasta de prompts do agente (`skills/*/SKILL.md`, nome e descrição do cabeçalho)."""
    skills: list[dict[str, str]] = []
    for path in sorted((spec.prompts.root / "skills").glob("*/SKILL.md")):
        try:
            head = _FRONT_MATTER.match(path.read_text(encoding="utf-8"))
        except OSError:
            logger.exception("falha ao ler a skill %s", path)
            continue
        fields = dict(line.split(":", 1) for line in (head.group(1).splitlines() if head else []) if ":" in line)
        skills.append({"name": fields.get("name", path.parent.name).strip(), "description": fields.get("description", "").strip()})
    return skills


def agent_detail(spec: AgentSpec) -> dict[str, Any]:
    """Tudo o que a tela mostra de um agente: resumo, prompt, tools, skills, subagents e limites."""
    return {
        **_summary(spec),
        "system_prompt": spec.prompts.system_prompt.strip(),
        "tools": _tools(spec),
        "skills": _skills(spec),
        "subagents": [{"name": d.name, "description": d.description} for d in spec.subagents],
        "dynamic_subagents": spec.dynamic_subagents,
        "limits": {"model_calls": spec.model_call_limit, "subagent_calls": spec.subagent_call_limit},
    }


def list_agents() -> dict[str, Any]:
    """`GET /api/agents`: resumo de cada agente do catálogo, na ordem dele, e o padrão."""
    return {"default": DEFAULT_AGENT, "agents": [_summary(load_agent(agent_id)) for agent_id in AGENTS]}


def get_agent(agent_id: str) -> dict[str, Any] | None:
    """`GET /api/agents/<id>`: o detalhe do agente, ou None se ele não está no catálogo."""
    if agent_id not in AGENTS:
        return None
    return agent_detail(load_agent(agent_id))
