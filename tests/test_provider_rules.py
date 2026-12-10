"""Limite de saída enviado a cada provedor.

Teste (sem custo): `uv run --with pytest python -m pytest tests/test_provider_rules.py`.
"""

from __future__ import annotations

import pytest

from src.harness.model.model_config import ModelConfig
from src.harness.model.provider_rules import DEFAULT_RULES, build_kwargs


def _kwargs(spec: str, **params):
    return build_kwargs(ModelConfig.from_spec(spec, **params), DEFAULT_RULES)


@pytest.mark.parametrize("thinking", [None, "off", "low", "medium", "high"])
def test_anthropic_default_max_tokens_fits_long_files(thinking):
    assert _kwargs("anthropic:claude-sonnet-5-5", thinking=thinking)["max_tokens"] == 32000


@pytest.mark.parametrize("thinking", [None, "low"])
def test_anthropic_explicit_max_tokens_wins(thinking):
    assert _kwargs("anthropic:claude-sonnet-5-5", max_tokens=8000, thinking=thinking)["max_tokens"] == 8000


def test_other_providers_get_no_default_limit():
    assert "max_tokens" not in _kwargs("openai:gpt-6.1-sol")
