"""Catálogo de aplicações: o único lugar de `applications` que as interfaces consultam.

Aplicação nova: criar a pasta dela e acrescentar uma linha em `APPLICATIONS`.
Teste (sem custo): `uv run python src/applications/catalog.py`; esperado "catalog: ok".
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
            "Turn messy text into data you can trust. Paste an email, an invoice, a batch of reviews or a transcript, "
            "describe the fields you want on a visual board, and get back clean JSON that follows your schema.\n\n"
            "Every result is checked before you see it. If the model gets a value wrong, it is shown the error and "
            "tries again, so what comes out is valid, typed and ready to plug into your code, spreadsheet or workflow."
        ),
    ),
    # Front-end only for now: the screen simulates the images in the browser; there is no runner in `server/applications.py` yet.
    "images": Application(
        name="Image Studio",
        summary="Chat your way to images, with full control over size, style and model.",
        description=(
            "Describe what you imagine and watch it appear. Chat with the studio, get one to four images at a time, "
            "and keep going: ask for variations, open any picture full size or download it.\n\n"
            "A side panel puts the controls in your hands: aspect ratio and resolution, style, model and quality, "
            "temperature, guidance, seed, and the system and negative prompts that steer the result."
        ),
    ),
}


if __name__ == "__main__":
    assert "parser" in APPLICATIONS
    for key, app in APPLICATIONS.items():
        assert key == key.strip().lower() and key, key
        assert app.name.strip() and app.summary.strip() and app.description.strip(), key
    print("catalog: ok")
