"""Preços dos modelos e cálculo do custo de uma chamada ao LLM.

Valores em USD por 1 milhão de tokens, tabela Standard (API direta), copiados em 2026-11-30 de:
  https://developers.openai.com/api/docs/pricing
  https://developers.openai.com/api/docs/models/o4-mini
  https://platform.claude.com/docs/en/about-claude/pricing
Ficam de fora: batch, flex e fast, acréscimo por região e serviços pagos que não são o modelo (Tavily).
Preço mudou ou modelo novo: editar `DEFAULT_PRICES`.

Como testar (na raiz do repo, sem custo de API):
  uv run python -m deep_agents.harness.model.pricing
Confere o cálculo de uma chamada com cache. Saída esperada: pricing ok: US$ 0.141000
"""

from __future__ import annotations

import logging
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

logger = logging.getLogger("deep_agents.pricing")

_SNAPSHOT_SUFFIX = re.compile(r"-(\d{4}-\d{2}-\d{2}|\d{8})$")


@dataclass(frozen=True)
class TokenUsage:
    """Tokens de uma chamada. `input_tokens` é o total de entrada e já inclui os de cache (`cache_read_tokens` e
    `cache_creation_tokens`); `cache_creation_1h_tokens` é a parte da gravação com validade de 1 hora."""

    input_tokens: int
    output_tokens: int
    cache_read_tokens: int = 0
    cache_creation_tokens: int = 0
    cache_creation_1h_tokens: int = 0


@dataclass(frozen=True)
class ModelPrice:
    """Preço de um modelo por 1M de tokens: `input`, `output`, `cache_read`, `cache_write` e `cache_write_1h`
    (None = mesmo preço da entrada; no de 1 hora, o da gravação comum). `long` vale para o prompt inteiro quando a
    entrada passa de `long_above` tokens."""

    input: float
    output: float
    cache_read: float | None = None
    cache_write: float | None = None
    cache_write_1h: float | None = None
    long_above: int | None = None
    long: ModelPrice | None = None

    def cost(self, usage: TokenUsage) -> float | None:
        """Custo em USD da chamada, ou None se não der para calcular."""
        try:
            is_long = self.long is not None and self.long_above is not None and usage.input_tokens > self.long_above
            tier = self.long if is_long else self
            read_rate = tier.input if tier.cache_read is None else tier.cache_read
            write_rate = tier.input if tier.cache_write is None else tier.cache_write
            hour_rate = write_rate if tier.cache_write_1h is None else tier.cache_write_1h
            read = usage.cache_read_tokens
            write = usage.cache_creation_tokens
            hour = min(usage.cache_creation_1h_tokens, write)
            plain = max(usage.input_tokens - read - write, 0)
            total = (plain * tier.input + read * read_rate + (write - hour) * write_rate + hour * hour_rate
                     + usage.output_tokens * tier.output)
            return total / 1_000_000
        except Exception:
            logger.exception("falha ao calcular o custo de %s", usage)
            return None


DEFAULT_PRICES: dict[str, ModelPrice] = {
    "gpt-6.1-sol": ModelPrice(2.00, 10.00, 0.10, 2.50, long_above=272_000, long=ModelPrice(4.00, 15.00, 0.20, 5.00)),
    "gpt-5.4": ModelPrice(2.50, 15.00, 0.25, long_above=272_000, long=ModelPrice(5.00, 22.50, 0.50)),
    "gpt-5": ModelPrice(1.25, 10.00, 0.125),
    "gpt-5-mini": ModelPrice(0.25, 2.00, 0.025),
    "gpt-5-nano": ModelPrice(0.05, 0.40, 0.005),
    "gpt-4.1": ModelPrice(2.00, 8.00, 0.50),
    "gpt-4o": ModelPrice(2.50, 10.00, 1.25),
    "o3": ModelPrice(2.00, 8.00, 0.50),
    "o4-mini": ModelPrice(1.10, 4.40, 0.275),
    "claude-fable-5-2": ModelPrice(8.00, 40.00, 0.20, 10.00, 16.00),
    "claude-opus-5-5": ModelPrice(4.00, 20.00, 0.20, 5.00, 8.00),
    "claude-sonnet-5-5": ModelPrice(2.00, 10.00, 0.10, 2.50, 4.00),
    "claude-haiku-5-5": ModelPrice(0.10, 0.50, 0.01, 0.125, 0.20, long_above=100_000,
                                   long=ModelPrice(0.50, 2.50, 0.05, 0.625, 1.00)),
}


class PriceTable:
    """Acha o preço de um modelo e calcula o custo. Parâmetro `prices`: {modelo: `ModelPrice` ou (entrada, saída)};
    None = `DEFAULT_PRICES`; {} = sem preço nenhum."""

    def __init__(self, prices: Mapping[str, ModelPrice | tuple[float, float]] | None = None) -> None:
        self.prices: dict[str, ModelPrice] = {}
        source = DEFAULT_PRICES if prices is None else prices
        for name, price in source.items():
            try:
                self.prices[name] = price if isinstance(price, ModelPrice) else ModelPrice(*price)
            except Exception:
                logger.exception("preço inválido para o modelo %s: %r", name, price)

    def find(self, model: str | None) -> ModelPrice | None:
        """Preço pelo nome exato; um snapshot datado (`gpt-5-mini-2025-08-07`) usa o do nome base."""
        try:
            if not model:
                return None
            return self.prices.get(model) or self.prices.get(_SNAPSHOT_SUFFIX.sub("", model))
        except Exception:
            logger.exception("falha ao procurar o preço de %r", model)
            return None

    def cost(self, models: Iterable[str | None], usage: TokenUsage) -> float | None:
        """Custo pelo primeiro nome de `models` que tiver preço; None sem preço ou sem tokens informados."""
        try:
            if usage.input_tokens <= 0 and usage.output_tokens <= 0:
                return None
            for model in models:
                price = self.find(model)
                if price is not None:
                    return price.cost(usage)
        except Exception:
            logger.exception("falha ao calcular o custo")
        return None


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    sample = TokenUsage(input_tokens=100_000, output_tokens=5_000, cache_read_tokens=60_000, cache_creation_tokens=10_000)
    total = PriceTable().cost(["claude-sonnet-5-5"], sample)
    assert total is not None and abs(total - 0.141) < 1e-9, f"custo inesperado: {total}"
    print(f"pricing ok: US$ {total:.6f}")
