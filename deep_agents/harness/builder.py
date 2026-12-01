"""AgentBuilder: monta um agente a partir de uma definição (`AgentSpec`).

Teste (sem custo): `uv run --with pytest python -m pytest tests/test_agents.py tests/test_streaming_e2e.py`.
"""

from __future__ import annotations

import logging
from typing import Any

from deepagents import create_deep_agent
from dotenv import load_dotenv
from langchain.agents.middleware import ModelCallLimitMiddleware
from langchain_quickjs import CodeInterpreterMiddleware

from deep_agents.harness.memory.build_memory import MemoryBuilder
from deep_agents.harness.model.llm_gateway import LLMGateway
from deep_agents.harness.model.model_config import ModelConfig
from deep_agents.harness.prompts.agent_prompts import AgentPrompts
from deep_agents.harness.prompts.profile_scope import harness_profile_scope
from deep_agents.harness.prompts.user_instructions import UserInstructionsMiddleware
from deep_agents.harness.prompts.workspace import WorkspaceAccess
from deep_agents.harness.spec import AgentSpec
from deep_agents.harness.subagents.build_subagents import SubagentBuilder
from deep_agents.harness.toolkit.build_toolkit import ToolkitBuilder

load_dotenv()

logger = logging.getLogger(__name__)


class AgentBuilder:
    """Monta o agente peça por peça: cada método `build_*` cuida de uma parte e lê o `spec`.

    - modelo    -> LLMGateway (regras por provedor + métricas em gateway.history)
    - prompt    -> AgentPrompts (system prompt, regras .md, backend, permissões)
    - tools     -> ToolkitBuilder
    - subagents -> SubagentBuilder (o principal os chama com a tool `task`)
    - memory    -> MemoryBuilder (resumo do contexto) e o teto de chamadas ao modelo
    `build()` junta tudo em `create_deep_agent`, com o perfil do harness do spec.
    """

    def __init__(
        self,
        spec: AgentSpec,
        config: ModelConfig,
        memory: MemoryBuilder | None = None,
        toolkit: ToolkitBuilder | None = None,
    ) -> None:
        """`config` pode diferir de `spec.model` (troca de modelo). `memory` e `toolkit` permitem compartilhar a
        sessão e o canal lateral entre reconstruções; omitidos, são criados a partir do `spec`."""
        self.spec = spec
        self.config = config
        self.gateway = LLMGateway(config)
        self.prompts = AgentPrompts(spec.prompts, WorkspaceAccess(spec.workspace))
        self.memory = memory or MemoryBuilder(spec.memory, spec.data_dir)
        self.toolkit = toolkit or ToolkitBuilder(spec.toolkit_config(), groups=spec.group_factories())
        self.subagents = SubagentBuilder(spec.subagents, spec.subagent_call_limit)

    def build_model(self) -> Any:
        """Modelo de chat criado pelo gateway (com as regras do provedor aplicadas)."""
        return self.gateway.build()

    def build_prompt(self) -> dict[str, Any]:
        """Argumentos de prompt do `create_deep_agent`."""
        return {
            "system_prompt": self.prompts.system_prompt,
            "memory": self.prompts.memory_files,
            "skills": self.prompts.skills,
            "backend": self.prompts.backend,
            "permissions": self.prompts.permissions,
        }

    def build_tools(self) -> list[Any]:
        """Tools habilitadas; elas publicam no canal lateral `self.toolkit.channel`."""
        return self.toolkit.build()

    def build_subagents(self) -> list[dict[str, Any]]:
        """Subagents do spec, cada um só com as tools que declarou, no mesmo canal lateral."""
        return self.subagents.build(self.build_model(), self.toolkit)

    def build_dynamic(self) -> list[Any]:
        """Subagents dinâmicos: a tool `eval` (REPL JavaScript), de dentro da qual o principal despacha os
        subagents registrados com `task()`. Sem `ptc`: o código não enxerga as tools do agente."""
        if not self.spec.dynamic_subagents:
            return []
        return [CodeInterpreterMiddleware(subagents=True, max_subagent_concurrency=self.spec.dynamic_concurrency)]

    def build_instructions(self) -> list[Any]:
        """Preferências pessoais enviadas pela interface web (sem elas o prompt não muda)."""
        return [UserInstructionsMiddleware()]

    def build_memory(self) -> dict[str, Any]:
        """Middlewares de memória: o resumo do contexto e o teto de chamadas ao modelo."""
        summarizer = self.memory.summarization(self.build_model(), self.prompts.backend, self.spec.prompts.summary_prompt)
        limit = ModelCallLimitMiddleware(run_limit=self.spec.model_call_limit, exit_behavior="end")
        return {"middleware": [summarizer, limit]}

    def build(self) -> tuple[Any, LLMGateway]:
        """Cria o agente e devolve (agent, gateway). Levanta a exceção original se a criação falhar."""
        try:
            arguments = {
                "model": self.build_model(),
                "tools": self.build_tools(),
                "subagents": self.build_subagents(),
                **self.build_prompt(),
                **self._with_extras(self.build_memory()),
            }
            with harness_profile_scope(self.config.spec, self.spec.profile):
                agent = create_deep_agent(**arguments)
        except Exception as error:
            logger.debug("falha ao montar o agente %s: %s", self.spec.id, error)
            raise
        return agent, self.gateway

    def _with_extras(self, memory_args: dict[str, Any]) -> dict[str, Any]:
        """Acrescenta aos middlewares de memória os subagents dinâmicos (se ligados) e as preferências."""
        return {**memory_args, "middleware": [*memory_args["middleware"], *self.build_dynamic(), *self.build_instructions()]}
