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
        summary="Trasforma un testo in JSON validato da uno schema.",
        description=(
            "Legge un testo libero e lo trasforma in un JSON che rispetta uno schema definito in precedenza, "
            "seguendo un prompt di sistema. Il risultato viene validato: se non rispetta lo schema, non viene accettato."
        ),
    ),
}


if __name__ == "__main__":
    assert "parser" in APPLICATIONS
    for key, app in APPLICATIONS.items():
        assert key == key.strip().lower() and key, key
        assert app.name.strip() and app.summary.strip() and app.description.strip(), key
    print("catalog: ok")
