"""Opções dos seletores /temperatura e /thinking e interpretação do que foi digitado."""

from __future__ import annotations

# Opções dos seletores /temperatura e /thinking: (rótulo, valor). None = padrão do modelo.
TEMPERATURES: list[tuple[str, float | None]] = [
    ("Padrão del modello", None),
    ("0.0  · preciso, deterministico", 0.0),
    ("0.3  · equilibrato", 0.3),
    ("0.7  · creativo", 0.7),
    ("1.0  · molto creativo", 1.0),
]

THINKING_LEVELS: list[tuple[str, str | None]] = [
    ("Padrão del modello", None),
    ("Disattivato", "off"),
    ("Basso", "low"),
    ("Medio", "medium"),
    ("Alto", "high"),
]

_THINKING_ALIASES = {
    "default": None, "auto": None, "padrao": None, "padrão": None, "predefinito": None,
    "off": "off", "no": "off", "disattivato": "off", "spento": "off",
    "low": "low", "basso": "low",
    "medium": "medium", "medio": "medium",
    "high": "high", "alto": "high",
}


def parse_temperature(text: str) -> tuple[bool, float | None]:
    """"0.7" -> (True, 0.7); "default" -> (True, None); inválido -> (False, None)."""
    text = text.strip().lower().replace(",", ".")
    if text in {"default", "auto", "padrao", "padrão", "predefinito"}:
        return True, None
    try:
        value = float(text)
    except ValueError:
        return False, None
    return (0.0 <= value <= 2.0), value


def parse_thinking(text: str) -> tuple[bool, str | None]:
    """"high"/"alto" -> (True, "high"); "default" -> (True, None); inválido -> (False, None)."""
    key = text.strip().lower()
    return (key in _THINKING_ALIASES), _THINKING_ALIASES.get(key)
