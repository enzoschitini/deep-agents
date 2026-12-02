"""Catálogo de aplicações: o único lugar de `applications` que as interfaces consultam.

Aplicação nova: criar a pasta dela e acrescentar uma linha em `APPLICATIONS`.
Teste (sem custo): `uv run python deep_agents/applications/catalog.py`; esperado "catalog: ok".
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Application:
    """Como as interfaces mostram uma aplicação: `name` (título), `summary` (uma linha) e `description` (o que ela faz)."""

    name: str
    summary: str
    description: str


APPLICATIONS: dict[str, Application] = {
    "parser": Application(
        name="Parser",
        summary="Turns a text into JSON validated against a schema.",
        description=(
            "Reads free-form text and turns it into JSON that follows a previously defined schema, "
            "following a system prompt. The result is validated: if it does not match the schema, it is not accepted."
        ),
    ),
}


if __name__ == "__main__":
    assert "parser" in APPLICATIONS
    for key, app in APPLICATIONS.items():
        assert key == key.strip().lower() and key, key
        assert app.name.strip() and app.summary.strip() and app.description.strip(), key
    print("catalog: ok")
