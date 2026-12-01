"""Resumo de uso para a página de configurações, lido do rastreamento local (turnos da web e da CLI)."""

from __future__ import annotations

import logging
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from deep_agents.harness.tracing.repository import TraceRepository

PERIODS = {"7d": 7, "30d": 30, "all": None}
PAGE = 500
MAX_DAYS = 62
MAX_WEEKS = 60
TOP_TOOLS = 8
SUMMED = ("input_tokens", "output_tokens", "total_tokens", "cache_read_tokens", "llm_calls", "tool_calls", "subagent_calls")

logger = logging.getLogger(__name__)


def _total(rows: Iterable[dict], key: str) -> int:
    return int(sum(row.get(key) or 0 for row in rows))


def _cost(rows: Iterable[dict]) -> float | None:
    costs = [row["cost_usd"] for row in rows if row.get("cost_usd") is not None]
    return round(sum(costs), 6) if costs else None


class UsageReport:
    """Agrega os runs de `data_dir` (pasta do rastreamento; None = sem rastreamento). `enabled` diz se ele grava."""

    def __init__(self, data_dir: Path | str | None, enabled: bool = True) -> None:
        self.repository = TraceRepository(data_dir) if data_dir is not None else None
        self.enabled = enabled and data_dir is not None

    def build(self, period: str, now: datetime | None = None) -> dict[str, Any]:
        """Totais, série por dia/semana/mês (hora local), modelos, ferramentas e origem. `period`: 7d, 30d ou all."""
        if period not in PERIODS:
            raise ValueError(f"periodo non valido: {period}")
        try:
            now = (now or datetime.now()).astimezone()
            params = self._params(period, now)
            rows = self._rows(params)
            bucket, series = self._series(rows, period, now)
            return {
                "enabled": self.enabled, "period": period, "bucket": bucket, "series": series,
                "totals": self._summary(rows), "by_model": self._by_model(rows),
                "by_tool": self._by_tool(params) if rows else [], "origins": self._origins(rows),
            }
        except Exception:
            logger.exception("falha ao montar o resumo de uso (%s)", period)
            raise

    @staticmethod
    def _params(period: str, now: datetime) -> dict[str, str]:
        params = {"until": now.isoformat()}
        days = PERIODS[period]
        if days is not None:
            first = now.date() - timedelta(days=days - 1)
            params["since"] = datetime.combine(first, datetime.min.time()).astimezone().isoformat()
        return params

    def _rows(self, params: dict[str, str]) -> list[dict]:
        rows: list[dict] = []
        while self.repository is not None:
            page = self.repository.runs({**params, "limit": str(PAGE), "offset": str(len(rows))})
            rows.extend(page["items"])
            if not page["items"] or len(rows) >= page["total"]:
                break
        return rows

    @staticmethod
    def _summary(rows: list[dict]) -> dict[str, Any]:
        summary: dict[str, Any] = {key: _total(rows, key) for key in SUMMED}
        summary.update(runs=len(rows), cost_usd=_cost(rows),
                       unpriced_runs=sum(1 for row in rows if row.get("cost_usd") is None),
                       errors=sum(1 for row in rows if row.get("status") == "error"),
                       sessions=len({row.get("session_id") for row in rows if row.get("session_id")}))
        return summary

    def _series(self, rows: list[dict], period: str, now: datetime) -> tuple[str, list[dict]]:
        today = now.date()
        dated = [(self._day(row), row) for row in rows]
        dated = [(day, row) for day, row in dated if day is not None]
        days = PERIODS[period]
        first = today - timedelta(days=days - 1) if days else min((day for day, _ in dated), default=today)
        span = (today - first).days + 1
        bucket = "day" if span <= MAX_DAYS else "week" if span <= MAX_WEEKS * 7 else "month"
        groups: dict[date, list[dict]] = {
            self._start(first + timedelta(days=offset), bucket): [] for offset in range(span)
        }
        for day, row in dated:
            groups.setdefault(self._start(day, bucket), []).append(row)
        return bucket, [
            {"date": start.isoformat(), "runs": len(items), "total_tokens": _total(items, "total_tokens"),
             "cost_usd": _cost(items) if items else 0.0}
            for start, items in sorted(groups.items())
        ]

    @staticmethod
    def _day(row: dict) -> date | None:
        try:
            return datetime.fromisoformat(str(row.get("started_at")).replace("Z", "+00:00")).astimezone().date()
        except ValueError:
            logger.warning("run %s sem data válida", row.get("run_id"))
            return None

    @staticmethod
    def _start(day: date, bucket: str) -> date:
        if bucket == "week":
            return day - timedelta(days=day.weekday())
        return day.replace(day=1) if bucket == "month" else day

    @staticmethod
    def _by_model(rows: list[dict]) -> list[dict]:
        groups: dict[str, list[dict]] = {}
        for row in rows:
            groups.setdefault(row.get("model") or "sconosciuto", []).append(row)
        result = [{"model": model, "runs": len(items), "total_tokens": _total(items, "total_tokens"),
                   "cost_usd": _cost(items)} for model, items in groups.items()]
        return sorted(result, key=lambda item: (-(item["cost_usd"] or 0), -item["total_tokens"]))

    def _by_tool(self, params: dict[str, str]) -> list[dict]:
        if self.repository is None:
            return []
        tools = self.repository.stats({**params, "bucket": "day"})["by_tool"]
        return [{"name": tool["name"], "calls": tool["calls"], "errors": tool["errors"], "avg_s": tool.get("avg_s")}
                for tool in tools[:TOP_TOOLS]]

    @staticmethod
    def _origins(rows: list[dict]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for row in rows:
            origin = row.get("origin") or "altro"
            counts[origin] = counts.get(origin, 0) + 1
        return counts
