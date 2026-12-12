"""AgentRuntime: o padrão que toda interface usa para subir e manter um agente.

Teste (sem custo): `uv run --with pytest python -m pytest tests/test_agents.py -k "runtime or model"`.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from src.harness.attachments.store import AttachmentStore
from src.harness.builder import AgentBuilder
from src.harness.document_sources import DocumentSourceStore
from src.harness.memory.build_memory import MemoryBuilder
from src.harness.model.llm_gateway import LLMGateway
from src.harness.model.model_config import ModelConfig
from src.harness.spec import AgentSpec
from src.storage.factory import Storage
from src.harness.streaming.options import StreamOptions
from src.harness.toolkit.build_toolkit import ToolkitBuilder
from src.harness.toolkit.side_channel import SideChannel
from src.harness.tracing import TraceOptions, Tracer, build_config_snapshot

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
    startup_error: str | None = None
    document_sources: DocumentSourceStore | None = None

    @staticmethod
    def stream_options_for(spec: AgentSpec) -> StreamOptions:
        """Streaming palavra a palavra; o começo do prompt de resumo identifica as chamadas de resumo."""
        return StreamOptions(granularity="word", summary_marker=spec.prompts.summary_prompt[:_MARKER_CHARS])

    @classmethod
    def start(cls, spec: AgentSpec) -> AgentRuntime:
        """Cria memória (sessão nova), toolkit, rastreamento, anexos e o agente de `spec`.
        Sem credenciais do modelo o runtime sobe sem agente (`agent=None`) e guarda o motivo em `startup_error`."""
        try:
            storage = Storage.open(spec.storage)
            memory = MemoryBuilder(spec.memory, storage.database)
            channel = SideChannel(session_provider=lambda: memory.session_id)
            toolkit = ToolkitBuilder(spec.toolkit_config(), channel, groups=spec.group_factories())
            stream_options = cls.stream_options_for(spec)
            tracer = Tracer(
                TraceOptions(base_dir=storage.tracing_dir, summary_marker=stream_options.summary_marker),
                config_snapshot=lambda config: build_config_snapshot(config, spec, streaming=stream_options),
                session_provider=lambda: memory.session_id,
            )
            attachments = AttachmentStore(storage.database.collection("attachments"), storage.files, spec.workspace)
            documents = DocumentSourceStore(storage.database.collection("message_documents"))
            runtime = cls(spec, memory, toolkit, tracer, attachments, stream_options, document_sources=documents)
            runtime.start_agent()
            return runtime
        except Exception as error:
            logger.error("failed to start agent %s: %s: %s", spec.id, type(error).__name__, error)
            raise

    def start_agent(self) -> None:
        """Monta o agente do modelo da spec; se falhar (ex.: chave ausente), mantém só o gateway e anota o motivo."""
        try:
            self.agent, self.gateway = self.create_agent(self.spec.model)
            self.startup_error = None
        except Exception as error:
            logger.warning("agent %s has no model available: %s: %s", self.spec.id, type(error).__name__, error)
            self.agent, self.gateway = None, LLMGateway(self.spec.model)
            self.startup_error = f"{type(error).__name__}: {error}"

    def create_agent(self, config: ModelConfig) -> tuple[Any, LLMGateway]:
        """Monta (agent, gateway) com `config`, reaproveitando memória e toolkit. Não troca os atuais."""
        return AgentBuilder(self.spec, config, memory=self.memory, toolkit=self.toolkit).build()
