"""Contrato entre a montagem de agentes e o harness: o que torna um agente diferente de outro.

Teste (sem custo): `uv run --with pytest python -m pytest tests/test_agents.py`; confere definições válidas e inválidas.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import NoReturn

from deepagents import HarnessProfile

from src.harness.attachments.tool import FileTools
from src.harness.model.model_config import ModelConfig
from src.harness.storage.factory import StorageSettings
from src.harness.subagents.base import SubagentDef
from src.harness.toolkit.base import ToolGroup
from src.harness.toolkit.side_channel import SideChannel

ToolFactory = Callable[[SideChannel], ToolGroup]
FILES_GROUP = "files"
_AGENT_ID = re.compile(r"^[a-z0-9][a-z0-9_-]*$")

logger = logging.getLogger(__name__)


class AgentSpecError(ValueError):
    """Agente fora do catálogo ou definição inválida."""


def reject(message: str) -> NoReturn:
    """Registra `message` no log e levanta `AgentSpecError`."""
    logger.error(message)
    raise AgentSpecError(message)


@dataclass(frozen=True)
class PromptSpec:
    """Textos de prompt de um agente. `root` tem `rules/` e `skills/` e é montada em `/prompts/`."""

    root: Path
    system_prompt: str
    today_prompt: str
    summary_prompt: str

    def __post_init__(self) -> None:
        """Confere a pasta e os marcadores `{today}` e `{messages}`."""
        if not Path(self.root).is_dir():
            reject(f"prompts.root non è una cartella: {self.root}")
        for name, marker in (("today_prompt", "{today}"), ("summary_prompt", "{messages}")):
            if marker not in getattr(self, name):
                reject(f"prompts.{name} deve contenere {marker}")


@dataclass(frozen=True)
class MemorySettings:
    """Banco da memória e números do resumo de contexto (disparo, corte e mensagens preservadas)."""

    database: str = "storage"
    trigger_tokens: int = 100_000
    trim_tokens: int | None = None
    keep_messages: int = 2


@dataclass(frozen=True)
class AgentSpec:
    """Tudo o que personaliza um agente. O harness recebe esta definição e não conhece valor nenhum.

    `tool_groups` é a lista de tools (nome do grupo -> fábrica que recebe o canal lateral); o grupo `files`
    é acrescentado pelo harness. `toolkit` desliga grupos ou escolhe tools (None = tudo ligado).
    """

    id: str
    model: ModelConfig
    workspace: Path
    storage: StorageSettings
    prompts: PromptSpec
    profile: HarnessProfile
    tool_groups: Mapping[str, ToolFactory]
    toolkit: Mapping[str, dict] | None = None
    subagents: tuple[type[SubagentDef], ...] = ()
    memory: MemorySettings = MemorySettings()
    dynamic_subagents: bool = False
    model_call_limit: int = 10
    subagent_call_limit: int = 6
    dynamic_concurrency: int = 6
    suggestions: tuple[tuple[str, str], ...] = ()
    name: str = ""          # nome para mostrar na interface (vazio = derivado do id)
    description: str = ""   # uma frase sobre o que o agente faz, mostrada no seletor de agentes

    def __post_init__(self) -> None:
        """Valida identificador, workspace, subagents e o nome de grupo reservado."""
        if not _AGENT_ID.match(self.id):
            reject(f"id non valido: {self.id!r} (usa a-z, 0-9, _ e -)")
        if not Path(self.workspace).is_dir():
            reject(f"workspace non è una cartella: {self.workspace}")
        names = [definition.name for definition in self.subagents]
        if len(names) != len(set(names)):
            reject(f"subagent ripetuto: {names}")
        if FILES_GROUP in self.tool_groups:
            reject(f"il gruppo {FILES_GROUP!r} è riservato al harness")

    def group_factories(self) -> dict[str, ToolFactory]:
        """Os grupos do agente mais o `files`, preso ao workspace dele."""
        return {**self.tool_groups, FILES_GROUP: partial(FileTools, root=Path(self.workspace))}

    def toolkit_config(self) -> dict[str, dict]:
        """Configuração efetiva da toolkit, na ordem em que os grupos foram declarados."""
        if self.toolkit is not None:
            return dict(self.toolkit)
        return {name: {"enabled": True, "tools": None} for name in self.group_factories()}
