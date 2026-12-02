"""Lista de aplicações da API web: traduz o catálogo no JSON de `GET /api/applications`.

Teste (sem custo): `uv run python deep_agents/frontend/web/server/applications.py`; esperado "applications: ok".
"""

import sys
from dataclasses import asdict
from pathlib import Path

# Permite rodar direto (botão Play / `python arquivo.py`): coloca a raiz do repo no sys.path.
_RAIZ = Path(__file__).resolve().parents[4]
if str(_RAIZ) not in sys.path:
    sys.path.insert(0, str(_RAIZ))

from deep_agents.applications.base import ApplicationError, ApplicationRunner  # noqa: E402
from deep_agents.applications.catalog import APPLICATIONS  # noqa: E402
from deep_agents.applications.parser.service import ParserService  # noqa: E402

# Quem executa cada aplicação. Aplicação nova: uma linha aqui (e a entrada em `applications/catalog.py`).
RUNNERS: dict[str, ApplicationRunner] = {
    "parser": ParserService(),
}


def list_applications() -> list[dict[str, str]]:
    """Uma entrada por aplicação do catálogo, na ordem dele: `id`, `name`, `summary` e `description`."""
    return [{"id": key, **asdict(app)} for key, app in APPLICATIONS.items()]


def _runner(app_id: str) -> ApplicationRunner:
    """O executor da aplicação, ou ApplicationError 404 se ela não existe ou não executa."""
    runner = RUNNERS.get(app_id)
    if runner is None:
        raise ApplicationError("applicazione non trovata", 404)
    return runner


def application_options(app_id: str) -> dict:
    """O que a tela da aplicação precisa para montar o formulário (`GET /api/applications/<id>/options`)."""
    return _runner(app_id).options()


def run_application(app_id: str, payload: dict) -> dict:
    """Executa a aplicação com o que a tela enviou (`POST /api/applications/<id>/run`)."""
    return _runner(app_id).run(payload)


if __name__ == "__main__":
    items = list_applications()
    assert [item["id"] for item in items] == list(APPLICATIONS)
    assert all(set(item) == {"id", "name", "summary", "description"} for item in items)
    assert set(RUNNERS) <= set(APPLICATIONS)
    try:
        run_application("inexistente", {})
    except ApplicationError as error:
        assert error.status == 404
    else:
        raise AssertionError("aplicação desconhecida deveria falhar")
    print("applications: ok")
