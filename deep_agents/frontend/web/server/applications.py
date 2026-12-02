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

from deep_agents.applications.catalog import APPLICATIONS  # noqa: E402


def list_applications() -> list[dict[str, str]]:
    """Uma entrada por aplicação do catálogo, na ordem dele: `id`, `name`, `summary` e `description`."""
    return [{"id": key, **asdict(app)} for key, app in APPLICATIONS.items()]


if __name__ == "__main__":
    items = list_applications()
    assert [item["id"] for item in items] == list(APPLICATIONS)
    assert all(set(item) == {"id", "name", "summary", "description"} for item in items)
    print("applications: ok")
