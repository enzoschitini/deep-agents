"""Catálogo de aplicações: o único lugar de `applications` que as interfaces consultam.

Aplicação nova: criar a pasta dela e acrescentar uma linha em `APPLICATIONS`.
Teste (sem custo): `uv run python deep_agents/applications/catalog.py`; esperado "catalog: ok".
"""

APPLICATIONS: dict[str, str] = {
    "parser": "Transforma um texto em JSON validado por um schema, seguindo um prompt de sistema.",
}


if __name__ == "__main__":
    assert "parser" in APPLICATIONS
    print("catalog: ok")
