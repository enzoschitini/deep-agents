"""Rastreamento de execuções do agente em JSONs (ver README.md): a classe `Tracer` é a única porta de entrada."""

from src.harness.tracing.options import TraceOptions
from src.harness.tracing.snapshot import build_config_snapshot
from src.harness.tracing.tracer import Tracer

__all__ = ["Tracer", "TraceOptions", "build_config_snapshot"]
