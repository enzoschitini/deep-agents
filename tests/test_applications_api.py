"""A lista de aplicações da API web: a função e a rota HTTP, sem modelo e sem custo."""
import json
import threading
import urllib.request

import pytest

from deep_agents.applications.catalog import APPLICATIONS
from deep_agents.frontend.web.server.app import make_server
from deep_agents.frontend.web.server.applications import list_applications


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

    monkeypatch.setattr("deep_agents.frontend.web.server.app.list_applications", broken)

    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(f"{base_url}/api/applications")

    assert error.value.code == 500
    assert json.loads(error.value.read())["error"] == "applicazioni non disponibili"
