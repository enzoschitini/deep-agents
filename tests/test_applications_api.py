"""A lista de aplicações da API web: a função e a rota HTTP, sem modelo e sem custo."""
import json
import threading
import urllib.error
import urllib.request

import pytest

from src.applications.base import ApplicationError
from src.applications.catalog import APPLICATIONS
from src.frontend.web.server.app import make_server
from src.frontend.web.server.applications import RUNNERS, list_applications


@pytest.fixture
def base_url():
    server = make_server(service=None, port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def test_the_list_follows_the_catalog_order_with_every_field():
    items = list_applications()

    assert [item["id"] for item in items] == list(APPLICATIONS)
    assert items[0] == {"id": "parser", **vars(APPLICATIONS["parser"])}


def test_the_route_answers_the_catalog_as_json(base_url):
    with urllib.request.urlopen(f"{base_url}/api/applications") as response:
        body = json.loads(response.read())

    assert response.status == 200
    assert response.headers["Content-Type"].startswith("application/json")
    assert body == list_applications()


def test_a_failure_in_the_catalog_becomes_a_500_with_a_message(base_url, monkeypatch):
    def broken():
        raise RuntimeError("catalogo rotto")

    monkeypatch.setattr("src.frontend.web.server.app.list_applications", broken)

    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(f"{base_url}/api/applications")

    assert error.value.code == 500
    assert json.loads(error.value.read())["error"] == "applications unavailable"


class FakeRunner:
    """Executor falso: devolve o que recebeu ou falha como pedido."""

    def options(self):
        return {"models": ["a:b"]}

    def run(self, payload):
        if payload.get("fail"):
            raise ApplicationError("o modelo não acertou", 422)
        return {"echo": payload}


def post(url, body):
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(request)


def test_the_run_route_hands_the_payload_to_the_runner(base_url, monkeypatch):
    monkeypatch.setitem(RUNNERS, "fake", FakeRunner())

    with post(f"{base_url}/api/applications/fake/run", {"text": "x" * 100_000}) as response:
        body = json.loads(response.read())

    assert len(body["echo"]["text"]) == 100_000


def test_the_options_route_answers_the_runner_options(base_url, monkeypatch):
    monkeypatch.setitem(RUNNERS, "fake", FakeRunner())

    with urllib.request.urlopen(f"{base_url}/api/applications/fake/options") as response:
        assert json.loads(response.read()) == {"models": ["a:b"]}


def test_an_expected_failure_keeps_its_status_and_message(base_url, monkeypatch):
    monkeypatch.setitem(RUNNERS, "fake", FakeRunner())

    with pytest.raises(urllib.error.HTTPError) as error:
        post(f"{base_url}/api/applications/fake/run", {"fail": True})

    assert error.value.code == 422
    assert json.loads(error.value.read())["error"] == "o modelo não acertou"


def test_an_unknown_application_is_a_404(base_url):
    with pytest.raises(urllib.error.HTTPError) as error:
        post(f"{base_url}/api/applications/inexistente/run", {})

    assert error.value.code == 404


@pytest.mark.parametrize("origin, host, allowed", [
    (None, "localhost:8000", True),
    ("http://localhost:8000", "localhost:8000", True),
    ("https://deep-agents-kbba.onrender.com", "deep-agents-kbba.onrender.com", True),
    ("https://evil.example.com", "deep-agents-kbba.onrender.com", False),
    ("http://localhost:9999", "localhost:8000", False),
    ("null", "localhost:8000", False),
])
def test_same_origin_accepts_http_and_https_for_the_same_host_only(origin, host, allowed):
    from types import SimpleNamespace
    from src.frontend.web.server.app import Handler

    fake = SimpleNamespace(headers={"Origin": origin, "Host": host} if origin else {"Host": host})

    assert Handler._same_origin(fake) is allowed
