"""Auditoria de um turno: cada ação do agente vira uma linha de log (o que ele fez, quanto levou, se falhou).

Como testar, na raiz do repositório (sem custo, sem rede):
    uv run --with pytest python -m pytest tests/test_web_logging.py

Níveis: INFO para o que o agente faz (tools, subagents, chamadas ao modelo, arquivos, resumo de contexto);
WARNING para ação que falhou e para avisos; DEBUG para eventos de depuração do streaming. O texto da resposta
(deltas) e o raciocínio nunca são registrados: só o resultado de cada ação.
"""

from __future__ import annotations

import logging

from src.harness.streaming.events import EventKind, Phase, StreamEvent, Visibility

logger = logging.getLogger(__name__)

SILENT_KINDS = frozenset({EventKind.RUN, EventKind.RESPONSE, EventKind.REASONING, EventKind.TOOL_ARGS})
SUMMARY_CHARS = 100
NOTICE_CHARS = 300


def _clip(text: object, limit: int = SUMMARY_CHARS) -> str:
    """text numa linha só, cortado em limit caracteres."""
    flat = " ".join(str(text or "").split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


def _seconds(value: float | None) -> str:
    """Duração legível ("1.8 s"), ou vazio quando não há."""
    return f"{value:.1f} s" if isinstance(value, (int, float)) else ""


def _tail(*parts: str) -> str:
    """As partes não vazias como " · a · b" (para anexar a uma frase); vazio se não houver nenhuma."""
    kept = [part for part in parts if part]
    return " · " + " · ".join(kept) if kept else ""


class TurnAudit:
    """Converte os `StreamEvent` de um turno em logs. Sem estado: pode ser usada por vários turnos."""

    def record(self, event: StreamEvent) -> None:
        """Registra event; uma falha ao montar a linha vira log e nunca interrompe o turno."""
        try:
            if event.kind in SILENT_KINDS:
                return
            level, message = self._describe(event)
            if message:
                logger.log(level, "%s", message)
        except Exception:
            logger.exception("failed to audit the event %s/%s", event.kind, event.phase)

    def _describe(self, event: StreamEvent) -> tuple[int, str]:
        """Nível e texto do log de event; texto vazio = nada a registrar."""
        who = "" if event.agent == "main" else f"[{event.agent}] "
        subject = f"{event.kind} {event.name}" if event.name else str(event.kind)
        elapsed = _seconds(event.duration_s)
        if event.kind == EventKind.NOTICE:
            return logging.WARNING, _clip(event.data.get("message") or event.label, NOTICE_CHARS)
        if event.phase == Phase.ERROR:
            return logging.WARNING, f"{who}{subject} failed" + _tail(elapsed, _clip(event.error, NOTICE_CHARS))
        if event.kind == EventKind.MODEL_CALL:
            return self._model_call(event, who, elapsed)
        if event.visibility == Visibility.DEBUG:
            return logging.DEBUG, f"{who}{subject} {event.phase}"
        if event.phase == Phase.START:
            return logging.INFO, f"{who}{_clip(event.label, 160) or subject}"
        if event.phase == Phase.END:
            return logging.INFO, f"{who}{subject} done" + _tail(elapsed, _clip(event.summary))
        return logging.DEBUG, ""

    def _model_call(self, event: StreamEvent, who: str, elapsed: str) -> tuple[int, str]:
        """Chamada ao modelo: só o fim interessa (modelo, tempo, tokens); o começo é DEBUG."""
        what = "context summary" if event.data.get("purpose") == "summary" else "model call"
        model = f" {event.name}" if event.name else ""
        if event.phase != Phase.END:
            return logging.DEBUG, f"{who}{what}{model} started"
        usage = event.data.get("usage") or {}
        tokens = f"{usage.get('input_tokens', 0)} in / {usage.get('output_tokens', 0)} out tokens" if usage else ""
        return logging.INFO, f"{who}{what}{model}" + _tail(elapsed, tokens, str(event.data.get("decision") or ""))
