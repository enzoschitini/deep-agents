"""Preenchimento do custo em runs já gravados: o resultado tem de ser igual ao de um run que já nasce com preço."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from deep_agents.harness.streaming import AgentStreamer
from deep_agents.harness.tracing.backfill_costs import CostBackfill
from tests.test_streaming_e2e import DelegatingStream, build, run
from tests.test_tracing import make_tracer

PRICE = (1000.0, 2000.0)


def record_run(tmp_path: Path, prices: dict) -> str:
    tracer = make_tracer(tmp_path)
    agent, gateway = build(DelegatingStream(), subagents=True)
    gateway.prices = prices
    handle, _ = run(AgentStreamer(agent, gateway, tracer=tracer, origin="cli"))
    return handle.run_id


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def costs_of(base: Path, run_id: str) -> dict:
    folder = base / "runs" / run_id
    doc = read(folder / "run.json")
    return {
        "calls": [c["cost_usd"] for c in read(folder / "llm_calls.json")["calls"]],
        "delegations": [d["totals"]["cost_usd"] for d in read(folder / "subagents.json")["delegations"]],
        "totals": doc["totals"]["cost_usd"],
        "by_agent": {name: a["cost_usd"] for name, a in doc["by_agent"].items()},
        "report": doc["report_summary"]["cost_usd"],
        "index_entry": doc["index_entry"]["cost_usd"],
        "events": [e["data"]["metrics"]["cost_usd"] for e in read(folder / "events.json")["events"]
                   if "cost_usd" in ((e.get("data") or {}).get("metrics") or {})],
        "index": next(r for r in read(base / "index.json")["runs"] if r["run_id"] == run_id)["cost_usd"],
        "session": read(base / "sessions.json")["sessions"]["sess-1"]["totals"]["cost_usd"],
    }


def model_names(base: Path, run_id: str) -> set:
    """Nomes gravados no run e o `_type` do modelo falso, que é o que o medidor ao vivo enxerga."""
    calls = read(base / "runs" / run_id / "llm_calls.json")["calls"]
    return {name for c in calls
            for name in (c["model"].get("returned"), c["model"].get("requested"), c["invocation_params"].get("_type"))
            if name}


def prices_for(tmp_path: Path) -> dict:
    probe = tmp_path / "probe"
    run_id = record_run(probe, {})
    return {name: PRICE for name in model_names(probe / "tracing", run_id)}


def test_backfill_matches_a_run_recorded_with_prices(tmp_path):
    prices = prices_for(tmp_path)
    live_id = record_run(tmp_path / "live", prices)
    old_id = record_run(tmp_path / "old", {})
    live, old_base = costs_of(tmp_path / "live" / "tracing", live_id), tmp_path / "old" / "tracing"
    assert live["totals"] > 0 and costs_of(old_base, old_id)["totals"] is None

    result = CostBackfill(old_base, prices=prices).run()

    assert result.updated == 1 and result.unpriced_models == [] and result.total_cost_usd == pytest.approx(live["totals"])
    assert costs_of(old_base, old_id) == live


def test_backfill_keeps_a_backup_of_the_original(tmp_path):
    prices = prices_for(tmp_path)
    run_id = record_run(tmp_path / "old", {})
    base = tmp_path / "old" / "tracing"

    result = CostBackfill(base, prices=prices).run()

    assert result.backup_dir.is_dir() and result.backup_dir.parent == base.parent
    assert costs_of(result.backup_dir, run_id)["totals"] is None


def test_backfill_twice_changes_nothing(tmp_path):
    prices = prices_for(tmp_path)
    record_run(tmp_path / "old", {})
    base = tmp_path / "old" / "tracing"
    CostBackfill(base, prices=prices).run()

    again = CostBackfill(base, prices=prices).run()

    assert again.updated == 0 and again.backup_dir is None


def test_backfill_never_replaces_a_saved_cost(tmp_path):
    prices = prices_for(tmp_path)
    run_id = record_run(tmp_path / "live", prices)
    base = tmp_path / "live" / "tracing"
    before = costs_of(base, run_id)

    result = CostBackfill(base, prices={name: (1.0, 1.0) for name in prices}).run()

    assert result.updated == 0 and costs_of(base, run_id) == before


def test_dry_run_writes_nothing(tmp_path):
    prices = prices_for(tmp_path)
    run_id = record_run(tmp_path / "old", {})
    base = tmp_path / "old" / "tracing"

    result = CostBackfill(base, prices=prices).run(dry_run=True)

    assert result.updated == 1 and result.total_cost_usd > 0 and result.backup_dir is None
    assert costs_of(base, run_id)["totals"] is None
    assert list(base.parent.glob("tracing-backup-*")) == []


def test_unknown_model_is_reported_and_stays_empty(tmp_path):
    run_id = record_run(tmp_path / "old", {})
    base = tmp_path / "old" / "tracing"

    result = CostBackfill(base, prices={}).run()

    assert result.updated == 0 and result.unpriced_models
    assert costs_of(base, run_id)["totals"] is None


def test_run_in_progress_is_skipped(tmp_path):
    base = tmp_path / "tracing"
    folder = base / "runs" / "abc"
    folder.mkdir(parents=True)
    (folder / "run.json").write_text(json.dumps({"run_id": "abc", "status": "running"}), encoding="utf-8")

    result = CostBackfill(base).run()

    assert result.scanned == 1 and result.updated == 0 and result.failed == []


def test_corrupt_run_does_not_stop_the_others(tmp_path):
    prices = prices_for(tmp_path)
    record_run(tmp_path / "old", {})
    base = tmp_path / "old" / "tracing"
    broken = base / "runs" / "zzz"
    broken.mkdir()
    (broken / "llm_calls.json").write_text("{", encoding="utf-8")

    result = CostBackfill(base, prices=prices).run()

    assert result.updated == 1 and result.failed == ["zzz"]
