"""O catálogo de agentes da API web e a troca de agente: sem modelo e sem custo."""
import json
import threading
import urllib.error
import urllib.request
from types import SimpleNamespace

import pytest

from deep_agents.agents.catalog import AGENTS, DEFAULT_AGENT
from deep_agents.frontend.web.server.agents import get_agent, list_agents
from deep_agents.frontend.web.server.app import make_server
from deep_agents.frontend.web.server.chat_service import ChatService


class FakeMemory:
    def __init__(self):
        self.sessions_started = 0

    def history(self):
        return []

    def new_session(self):
        self.sessions_started += 1


def fake_runtime(agent_id):
    return SimpleNamespace(spec=SimpleNamespace(id=agent_id, suggestions=()), memory=FakeMemory(), attachments=None,
                           gateway=SimpleNamespace(config=SimpleNamespace(spec="fake:m")))


@pytest.fixture
def base_url():
    server = make_server(service=None, port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def test_the_list_has_every_catalog_agent_in_order_and_the_default():
    body = list_agents()

    assert body["default"] == DEFAULT_AGENT
    assert [a["id"] for a in body["agents"]] == list(AGENTS)
    assert all(set(a) == {"id", "name", "description", "model"} for a in body["agents"])
    assert body["agents"][0]["name"] == "Laura"


def test_the_detail_exposes_prompt_tools_skills_and_subagents():
    detail = get_agent("laura")

    assert detail["system_prompt"].startswith("You are an expert researcher")
    tools = {t["name"]: t for t in detail["tools"]}
    assert {"internet_search", "similarity_search", "attach_file"} <= set(tools)
    assert tools["internet_search"]["group"] == "tavily" and tools["internet_search"]["description"]
    assert [s["name"] for s in detail["subagents"]] == ["pesquisador", "redator"]
    assert {s["name"] for s in detail["skills"]} >= {"busca-na-web"}


def test_an_unknown_agent_has_no_detail():
    assert get_agent("nope") is None


def test_the_routes_answer_json_and_404(base_url):
    with urllib.request.urlopen(f"{base_url}/api/agents") as response:
        assert json.loads(response.read()) == list_agents()
    with urllib.request.urlopen(f"{base_url}/api/agents/laura") as response:
        assert json.loads(response.read())["id"] == "laura"
    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(f"{base_url}/api/agents/nope")
    assert error.value.code == 404


def test_switching_starts_a_fresh_chat_on_the_target_and_keeps_runtimes(monkeypatch):
    other = fake_runtime("other")
    monkeypatch.setitem(AGENTS, "other", lambda: SimpleNamespace(id="other"))
    started = []
    first = fake_runtime("laura")
    service = ChatService(first, start_runtime=lambda spec: started.append(spec.id) or other)
    service.messages = [{"role": "user", "content": "hi"}]

    assert service.set_agent("other") is None
    assert (service.state_agent(), service.messages, started, other.memory.sessions_started) == ("other", [], ["other"], 1)

    assert service.set_agent("laura") is None   # volta sem recriar o runtime
    assert service.backend is first and started == ["other"]


def test_switching_is_refused_while_a_reply_runs_and_for_unknown_ids():
    service = ChatService(fake_runtime("laura"))

    assert service.set_agent("nope").startswith("invalid agent")
    assert service.set_agent("laura") is None
    service._busy.acquire()
    assert "in progress" in service.set_agent("laura")
