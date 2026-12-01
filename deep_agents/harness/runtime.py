"""AgentRuntime: o padrão que toda interface usa para subir e manter um agente.

Teste (sem custo): `uv run --with pytest python -m pytest tests/test_agents.py -k "runtime or model"`.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from deep_agents.harness.attachments.store import AttachmentStore
from deep_agents.harness.builder import AgentBuilder
from deep_agents.harness.memory.build_memory import MemoryBuilder
from deep_agents.harness.model.llm_gateway import LLMGateway
from deep_agents.harness.model.model_config import ModelConfig
from deep_agents.harness.spec import AgentSpec
from deep_agents.harness.streaming.options import StreamOptions
from deep_agents.harness.toolkit.build_toolkit import ToolkitBuilder
from deep_agents.harness.toolkit.side_channel import SideChannel
from deep_agents.harness.tracing import TraceOptions, Tracer, build_config_snapshot

_MARKER_CHARS = 40

logger = logging.getLogger(__name__)


@dataclass
class AgentRuntime:
    """Serviços vivos de um agente: o que sobrevive à troca de modelo e o agente atual com o seu gateway."""

    spec: AgentSpec
    memory: MemoryBuilder
    toolkit: ToolkitBuilder
    tracer: Tracer
    attachments: AttachmentStore
    stream_options: StreamOptions
    agent: Any = None
    gateway: LLMGateway | None = None

    @staticmethod
    def stream_options_for(spec: AgentSpec) -> StreamOptions:
        """Streaming palavra a palavra; o começo do prompt de resumo identifica as chamadas de resumo."""
        return StreamOptions(granularity="word", summary_marker=spec.prompts.summary_prompt[:_MARKER_CHARS])

    @classmethod
    def start(cls, spec: AgentSpec) -> AgentRuntime:
        """Cria memória (sessão nova), toolkit, rastreamento, anexos e o agente de `spec`."""
        try:
            memory = MemoryBuilder(spec.memory, spec.data_dir)
            channel = SideChannel(session_provider=lambda: memory.session_id)
            toolkit = ToolkitBuilder(spec.toolkit_config(), channel, groups=spec.group_factories())
            stream_options = cls.stream_options_for(spec)
            tracer = Tracer(
                TraceOptions(base_dir=spec.data_dir / "tracing", summary_marker=stream_options.summary_marker),
                config_snapshot=lambda config: build_config_snapshot(config, spec, streaming=stream_options),
                session_provider=lambda: memory.session_id,
            )
            attachments = AttachmentStore(spec.data_dir / "attachments", spec.workspace)
            runtime = cls(spec, memory, toolkit, tracer, attachments, stream_options)
            runtime.agent, runtime.gateway = runtime.create_agent(spec.model)
            return runtime
        except Exception as error:
            logger.error("falha ao subir o agente %s: %s: %s", spec.id, type(error).__name__, error)
            raise

    def create_agent(self, config: ModelConfig) -> tuple[Any, LLMGateway]:
        """Monta (agent, gateway) com `config`, reaproveitando memória e toolkit. Não troca os atuais."""
        return AgentBuilder(self.spec, config, memory=self.memory, toolkit=self.toolkit).build()
