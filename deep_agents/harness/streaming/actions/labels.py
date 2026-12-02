"""Rótulos em inglês para cada passo (campo `label` do StreamEvent) e o argumento principal de cada tool."""

from __future__ import annotations

from deep_agents.harness.streaming.actions.summarize import clip
from deep_agents.harness.streaming.events import EventKind, Phase

_GENERIC_KEYS = ("query", "path", "file_path", "url", "pattern")

_FILE_VERBS = {
    "ls": "Listing", "read_file": "Reading", "write_file": "Writing", "edit_file": "Editing",
    "glob": "Searching", "grep": "Searching",
}
_ASYNC_VERBS = {
    "start": "Starting an async subagent",
    "check": "Checking the async subagent",
    "update": "Updating the async subagent",
    "cancel": "Cancelling the async subagent",
    "list": "Listing async subagents",
}


def tool_hint(name: str | None, args: dict | None, limit: int = 80) -> str:
    """«argomento principale» para mostrar junto ao nome da tool ('' se não houver)."""
    args = args or {}
    for key in _GENERIC_KEYS:
        if isinstance(args.get(key), str) and args[key]:
            return f"“{clip(args[key], limit)}”"
    return ""


def _with(text: str, hint: str) -> str:
    return f"{text} {hint}" if hint else text


def _quoted(text: object, limit: int = 80) -> str:
    return f"“{clip(text, limit)}”" if text else ""


def label(kind: EventKind | str, phase: Phase | str, name: str | None = None,
          args: dict | None = None, data: dict | None = None) -> str:
    """Texto pronto, em inglês, do passo (`kind`/`phase`). `data` é o `data` do evento."""
    kind, phase = EventKind(kind), Phase(phase)
    args, data = args or {}, data or {}
    name = name or "?"
    start, end, error = phase == Phase.START, phase == Phase.END, phase == Phase.ERROR

    if kind == EventKind.MODEL_CALL:
        if data.get("purpose") == "summary":
            return "Summarizing the context…" if start else ("Context summarized" if end else "Summarization failed")
        if start:
            return "Asking the model…"
        if error:
            return "Model call failed"
        calls = (data.get("decision") or {}).get("tool_calls") or []
        return f"Model decides: {', '.join(c.get('name', '?') for c in calls)}" if calls else "Model is responding"
    if kind == EventKind.SUBAGENT:
        if start:
            return f"Consulting subagent {_with(name, _quoted(data.get('description') or args.get('description')))}…"
        return f"Subagent {name} finished" if end else f"Subagent {name} failed"
    if kind == EventKind.SUBAGENT_DYNAMIC:
        if start:
            return f"Starting dynamic subagent {_with(name, _quoted(data.get('description')))}…"
        if end:
            return f"Dynamic subagent {name} completed"
        return f"Dynamic subagent {name} failed" if error else f"Dynamic subagent {name}"
    if kind == EventKind.SKILL:
        skill = data.get("skill") or name
        return f"Reading skill {skill} failed" if error else f"Reading skill {skill}"
    if kind == EventKind.TODOS:
        if error:
            return "Plan update failed"
        done, total = data.get("done"), data.get("total")
        return f"Updating the plan ({done}/{total})" if done is not None and total is not None else "Updating the plan"
    if kind == EventKind.FILE:
        op = data.get("op") or name
        text = _with(_FILE_VERBS.get(op, "Using"), _quoted(data.get("path") or data.get("pattern")))
        return f"{text} — error" if error else text
    if kind == EventKind.CODE_EVAL:
        return "Running code in the REPL (eval)" if start else ("Code executed (eval)" if end else "Code error (eval)")
    if kind == EventKind.ASYNC_TASK:
        base = _ASYNC_VERBS.get(data.get("action") or "start", "Async subagent")
        return f"{base}…" if start else (f"{base}: done" if end else f"{base}: error")
    if kind == EventKind.SUMMARIZATION:
        if start:
            return "Summarizing the context…"
        return "Summarization failed" if error else "Context summarized"
    if kind == EventKind.INTERRUPT:
        return "Waiting for confirmation…"
    if kind == EventKind.GRAPH_STEP:
        return f"Graph step: {data.get('node') or name}"
    if kind == EventKind.CUSTOM:
        return "Custom event"
    if kind == EventKind.TOOL:
        if start:
            return f"Consulting tool {_with(name, tool_hint(name, args))}…"
        return f"Tool {name} completed" if end else f"Tool {name} failed"
    return ""
