"""Custo por chamada: tabela de preços, cache, faixas de contexto e o que o gateway grava em cada chamada."""

from __future__ import annotations

import uuid

import pytest
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, LLMResult

from deep_agents.harness.model.catalog import AVAILABLE_MODELS
from deep_agents.harness.model.llm_gateway import LLMGateway
from deep_agents.harness.model.metrics_callback import MetricsCallbackHandler
from deep_agents.harness.model.model_config import ModelConfig
from deep_agents.harness.model.pricing import PriceTable, TokenUsage

M = 1_000_000


def test_every_model_of_the_picker_has_a_price():
    table = PriceTable()
    missing = [m.model_id for m in AVAILABLE_MODELS if table.find(m.model_id) is None]
    assert missing == []


def test_input_and_output_are_priced_per_million():
    usage = TokenUsage(input_tokens=50_000, output_tokens=15_000)
    assert PriceTable().cost(["claude-opus-5-5"], usage) == pytest.approx(0.50)


def test_cache_read_and_write_have_their_own_price():
    usage = TokenUsage(input_tokens=100_000, output_tokens=0, cache_read_tokens=60_000, cache_creation_tokens=30_000)
    expected = (10_000 * 2.0 + 60_000 * 0.10 + 30_000 * 2.50) / M
    assert PriceTable().cost(["claude-sonnet-5-5"], usage) == pytest.approx(expected)


def test_one_hour_cache_write_is_charged_apart():
    usage = TokenUsage(input_tokens=30_000, output_tokens=0, cache_creation_tokens=30_000, cache_creation_1h_tokens=10_000)
    expected = (20_000 * 2.50 + 10_000 * 4.0) / M
    assert PriceTable().cost(["claude-sonnet-5-5"], usage) == pytest.approx(expected)


def test_model_without_cache_write_price_charges_it_as_input():
    usage = TokenUsage(input_tokens=1000, output_tokens=0, cache_creation_tokens=1000)
    assert PriceTable().cost(["gpt-5"], usage) == pytest.approx(1000 * 1.25 / M)


@pytest.mark.parametrize("model", ["gpt-5-mini-2025-08-07", "claude-haiku-5-5-20261001"])
def test_dated_snapshot_uses_the_base_price(model):
    assert PriceTable().cost([model], TokenUsage(input_tokens=10, output_tokens=10)) > 0


def test_similar_name_is_not_confused_with_another_model():
    assert PriceTable().find("gpt-5-mini") != PriceTable().find("gpt-5")
    assert PriceTable().find("gpt-5-turbo-inexistente") is None


def test_first_known_model_wins():
    usage = TokenUsage(input_tokens=M, output_tokens=0)
    assert PriceTable().cost([None, "desconhecido", "gpt-5"], usage) == pytest.approx(1.25)


@pytest.mark.parametrize("model, threshold, short, long", [
    ("gpt-6.1-sol", 272_000, 2.0, 4.0),
    ("claude-haiku-5-5", 100_000, 0.10, 0.50),
])
def test_long_prompt_uses_the_higher_tier(model, threshold, short, long):
    table = PriceTable()
    assert table.cost([model], TokenUsage(input_tokens=threshold, output_tokens=0)) == pytest.approx(threshold * short / M)
    assert table.cost([model], TokenUsage(input_tokens=threshold + 1, output_tokens=0)) == pytest.approx((threshold + 1) * long / M)


def test_unknown_model_or_missing_usage_has_no_cost():
    table = PriceTable()
    assert table.cost(["fake"], TokenUsage(input_tokens=10, output_tokens=10)) is None
    assert table.cost(["gpt-5"], TokenUsage(input_tokens=0, output_tokens=0)) is None


def test_simple_tuple_prices_still_work():
    table = PriceTable({"meu": (3.0, 15.0)})
    assert table.cost(["meu"], TokenUsage(input_tokens=M, output_tokens=M)) == pytest.approx(18.0)


def call_through(gateway: LLMGateway, model: str, usage: dict):
    with gateway.tracked_run() as (report, handlers):
        handler = next(h for h in handlers if isinstance(h, MetricsCallbackHandler))
        run_id = uuid.uuid4()
        handler.on_chat_model_start({}, [[]], run_id=run_id, invocation_params={"model": model})
        message = AIMessage("ok", usage_metadata=usage, response_metadata={"model_name": model})
        handler.on_llm_end(LLMResult(generations=[[ChatGeneration(message=message)]]), run_id=run_id)
    return report.calls[0]


def usage_of(input_tokens: int, output_tokens: int, **details) -> dict:
    return {"input_tokens": input_tokens, "output_tokens": output_tokens, "total_tokens": input_tokens + output_tokens,
            "input_token_details": details}


def test_gateway_saves_cost_by_default():
    gateway = LLMGateway(ModelConfig.from_spec("openai:gpt-6.1-sol"), model=object())
    call = call_through(gateway, "gpt-6.1-sol", usage_of(10_000, 100, cache_read=8000, cache_creation=1000))
    assert call.cost_usd == pytest.approx((1000 * 2.0 + 8000 * 0.10 + 1000 * 2.50 + 100 * 10.0) / M)


def test_gateway_with_empty_prices_saves_no_cost():
    gateway = LLMGateway(ModelConfig.from_spec("openai:gpt-6.1-sol"), model=object(), prices={})
    assert call_through(gateway, "gpt-6.1-sol", usage_of(10, 10)).cost_usd is None


def test_anthropic_ttl_breakdown_counts_as_cache_write():
    gateway = LLMGateway(ModelConfig.from_spec("anthropic:claude-sonnet-5-5"), model=object())
    usage = usage_of(3000, 0, cache_read=0, cache_creation=0, ephemeral_5m_input_tokens=2000, ephemeral_1h_input_tokens=1000)
    call = call_through(gateway, "claude-sonnet-5-5", usage)
    assert call.cache_creation_tokens == 3000 and call.cache_creation_1h_tokens == 1000
    assert call.cost_usd == pytest.approx((2000 * 2.50 + 1000 * 4.0) / M)
