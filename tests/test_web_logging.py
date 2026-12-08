"""Logs da interface web: auditoria das ações do agente e log das requisições HTTP."""

from __future__ import annotations

import json
import logging
import threading
import urllib.error
import urllib.request
from types import SimpleNamespace

import pytest

from src.frontend.web.server import app
from src.frontend.web.server.audit import TurnAudit
from src.harness.streaming.events import EventKind, Phase, StreamEvent, Visibility


def ev(kind, phase, **kw) -> StreamEvent:
    kw.setdefault("visibility", Visibility.SECONDARY)
    return StreamEvent(seq=0, ts=0.0, run_id="r1", id="x", kind=kind, phase=phase, **kw)


def audited(caplog, event: StreamEvent) -> list[logging.LogRecord]:
    caplog.clear()
    with caplog.at_level(logging.DEBUG, logger="src.frontend.web.server.audit"):
        TurnAudit().record(event)
    return list(caplog.records)


def test_tool_start_and_end_are_info_lines(caplog):
    (start,) = audited(caplog, ev(EventKind.TOOL, Phase.START, name="internet_search", label="Searching the web for “x”…"))
    assert start.levelno == logging.INFO and "Searching the web" in start.getMessage()
    (end,) = audited(caplog, ev(EventKind.TOOL, Phase.END, name="internet_search", duration_s=1.84, summary="5 results"))
    assert end.levelno == logging.INFO
    assert end.getMessage() == "tool internet_search done · 1.8 s · 5 results"


def test_failed_action_is_a_warning_with_the_cause(caplog):
    (record,) = audited(caplog, ev(EventKind.TOOL, Phase.ERROR, name="internet_search", error="timeout", duration_s=3.0))
    assert record.levelno == logging.WARNING
    assert record.getMessage() == "tool internet_search failed · 3.0 s · timeout"


def test_subagent_lines_carry_the_agent_name(caplog):
    (record,) = audited(caplog, ev(EventKind.TOOL, Phase.END, name="internet_search", agent="researcher", duration_s=1.0))
    assert record.getMessage().startswith("[researcher] tool internet_search done")


def test_model_call_reports_model_time_and_tokens(caplog):
    event = ev(EventKind.MODEL_CALL, Phase.END, name="openai:gpt", duration_s=2.25,
               data={"purpose": "agent", "usage": {"input_tokens": 120, "output_tokens": 40}, "decision": "tool_calls"})
    (record,) = audited(caplog, event)
    assert record.getMessage() == "model call openai:gpt · 2.2 s · 120 in / 40 out tokens · tool_calls"


def test_response_text_and_reasoning_are_never_logged(caplog):
    for kind in (EventKind.RESPONSE, EventKind.REASONING, EventKind.TOOL_ARGS, EventKind.RUN):
        assert audited(caplog, ev(kind, Phase.DELTA, data={"text": "secret text"})) == []


def test_debug_visibility_goes_to_debug_level(caplog):
    (record,) = audited(caplog, ev(EventKind.GRAPH_STEP, Phase.END, name="model", visibility=Visibility.DEBUG))
    assert record.levelno == logging.DEBUG


def test_notice_is_a_warning(caplog):
    (record,) = audited(caplog, ev(EventKind.NOTICE, Phase.INFO, data={"message": "saving failed"}))
    assert record.levelno == logging.WARNING and record.getMessage() == "saving failed"


def test_a_broken_event_never_raises(caplog):
    broken = SimpleNamespace(kind=EventKind.TOOL, phase=Phase.END)   # sem os demais campos
    caplog.clear()
    TurnAudit().record(broken)   # type: ignore[arg-type]
    assert caplog.records and caplog.records[-1].levelno == logging.ERROR


# ------------------------------------------------------------------ requisições HTTP
@pytest.fixture
def server():
    service = SimpleNamespace(state=lambda: {"ok": True}, stop=lambda: False, attachments=None)
    httpd = app.make_server(service, "127.0.0.1", 0)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def fetch(url: str, data: bytes | None = None) -> int:
    request = urllib.request.Request(url, data=data, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code


def request_lines(caplog) -> list[tuple[int, str]]:
    return [(r.levelno, r.getMessage()) for r in caplog.records if r.name == app.logger.name]


def test_api_request_is_info_with_status_and_time(server, caplog):
    with caplog.at_level(logging.DEBUG, logger=app.logger.name):
        assert fetch(f"{server}/api/state") == 200
    ((level, message),) = request_lines(caplog)
    assert level == logging.INFO
    assert message.startswith("GET /api/state → 200 (") and message.endswith(" ms)")


def test_static_file_is_debug_and_missing_one_is_warning(server, caplog):
    with caplog.at_level(logging.DEBUG, logger=app.logger.name):
        fetch(f"{server}/index.html")
        fetch(f"{server}/does-not-exist.js")
    levels = [level for level, _ in request_lines(caplog)]
    assert levels == [logging.DEBUG, logging.WARNING]


def test_post_from_another_origin_is_blocked_and_logged(server, caplog):
    request = urllib.request.Request(f"{server}/api/chat/stop", data=b"{}", method="POST",
                                     headers={"Origin": "http://evil.example"})
    with caplog.at_level(logging.DEBUG, logger=app.logger.name):
        with pytest.raises(urllib.error.HTTPError) as blocked:
            urllib.request.urlopen(request, timeout=5)
    assert blocked.value.code == 403
    messages = [message for _, message in request_lines(caplog)]
    assert any("blocked a POST" in m and "evil.example" in m for m in messages), messages
    assert any(m.startswith("POST /api/chat/stop → 403") for m in messages), messages


def test_dropped_connection_is_debug_not_a_traceback(caplog):
    httpd = app._Server(("127.0.0.1", 0), app.Handler)
    try:
        with caplog.at_level(logging.DEBUG, logger=app.logger.name):
            try:
                raise ConnectionResetError("reset")
            except ConnectionResetError:
                httpd.handle_error(None, ("127.0.0.1", 5000))
    finally:
        httpd.server_close()
    ((level, message),) = request_lines(caplog)
    assert level == logging.DEBUG and "dropped" in message
    assert json.dumps(message)   # só texto
