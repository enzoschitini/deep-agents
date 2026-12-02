"""Preenche o custo dos runs já gravados, a partir do modelo e dos tokens que estão em `llm_calls.json`.

Só preenche o que está sem custo (nunca troca um valor já salvo), usando os preços atuais de `model/pricing.py`.
Antes de escrever, copia a pasta inteira para `<pasta>-backup-<data>-<hora>`.

Como rodar (na raiz do repo, sem custo de API):
  uv run python -m deep_agents.harness.tracing.backfill_costs --dry-run   # só mostra o que mudaria
  uv run python -m deep_agents.harness.tracing.backfill_costs             # grava (com backup)
Opções: --data-dir PASTA (padrão: deep_agents/data/tracing) e --quiet (esconde o log info).
Saída esperada: runs lidos, runs atualizados, custo total preenchido, modelos sem preço e a pasta do backup.
"""

from __future__ import annotations

import argparse
import logging
import shutil
import sys
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from deep_agents.harness.model.pricing import ModelPrice, PriceTable, TokenUsage  # noqa: E402
from deep_agents.harness.tracing.options import DEFAULT_DIR  # noqa: E402
from deep_agents.harness.tracing.serialize import iso  # noqa: E402
from deep_agents.harness.tracing.store import TraceStore  # noqa: E402

logger = logging.getLogger("deep_agents.tracing")


@dataclass
class BackfillResult:
    """Resumo da execução: runs lidos e atualizados, custo preenchido, modelos sem preço, runs com falha e backup."""

    scanned: int = 0
    updated: int = 0
    total_cost_usd: float = 0.0
    unpriced_models: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    backup_dir: Path | None = None


@dataclass
class RunCosts:
    """Documentos de um run já com o custo, prontos para gravar: `run_id`, `files` (nome → conteúdo) e o custo novo."""

    run_id: str
    files: dict[str, Any]
    added_usd: float


class RunCostCalculator:
    """Calcula o custo de um run gravado e devolve os documentos atualizados, sem escrever nada. Parâmetros:
    `store` (leitura dos JSONs) e `prices` (`PriceTable`)."""

    def __init__(self, store: TraceStore, prices: PriceTable) -> None:
        self.store = store
        self.prices = prices

    def calculate(self, run_id: str, unpriced: set[str]) -> RunCosts | None:
        """None quando não há o que preencher; modelos sem preço entram em `unpriced`."""
        try:
            folder = self.store.run_dir(run_id)
            if not (folder / "llm_calls.json").exists():
                logger.info("run %s ainda sem llm_calls.json: ignorado", run_id)
                return None
            llm = self._read(folder / "llm_calls.json")
            added = self._price_calls(llm["calls"], unpriced)
            if added is None:
                return None
            files: dict[str, Any] = {"llm_calls.json": llm}
            run = self._read(folder / "run.json")
            self._update_run(run, llm["calls"])
            if (folder / "subagents.json").exists():
                files["subagents.json"] = self._update_subagents(self._read(folder / "subagents.json"), llm["calls"])
            if (folder / "events.json").exists():
                files["events.json"] = self._update_events(self._read(folder / "events.json"), run["totals"]["cost_usd"])
            files["run.json"] = run
            return RunCosts(run_id, files, added)
        except Exception:
            logger.exception("falha ao calcular o custo do run %s", run_id)
            raise

    def _read(self, path: Path) -> dict[str, Any]:
        doc = self.store.read_json(path)
        if not isinstance(doc, dict):
            logger.error("arquivo ilegível: %s", path)
            raise ValueError(f"arquivo ilegível: {path}")
        return doc

    def _price_calls(self, calls: list[dict], unpriced: set[str]) -> float | None:
        try:
            added = None
            for call in calls:
                if call.get("cost_usd") is not None:
                    continue
                raw = call.get("usage") or {}
                usage = TokenUsage(*(raw.get(key) or 0 for key in (
                    "input_tokens", "output_tokens", "cache_read_tokens", "cache_creation_tokens", "cache_creation_1h_tokens")))
                names = [(call.get("model") or {}).get(key) for key in ("returned", "requested")]
                cost = self.prices.cost(names, usage)
                if cost is not None:
                    call["cost_usd"] = cost
                    added = (added or 0.0) + cost
                elif usage.input_tokens or usage.output_tokens:
                    unpriced.add(next((name for name in names if name), "?"))
            return added
        except Exception:
            logger.exception("falha ao calcular o custo das chamadas")
            raise

    def _update_run(self, run: dict, calls: list[dict]) -> None:
        try:
            costs = [c["cost_usd"] for c in calls if c.get("cost_usd") is not None]
            total = round(sum(costs), 6) if costs else None
            run["totals"]["cost_usd"] = total
            run["index_entry"]["cost_usd"] = total
            if isinstance(run.get("report_summary"), dict):
                run["report_summary"]["cost_usd"] = sum(costs) if costs else None
            for name, agent in (run.get("by_agent") or {}).items():
                mine = [c["cost_usd"] for c in calls if c.get("agent") == name and c.get("cost_usd") is not None]
                agent["cost_usd"] = round(sum(mine), 6) if mine else None
        except Exception:
            logger.exception("falha ao atualizar os totais do run %s", run.get("run_id"))
            raise

    def _update_subagents(self, doc: dict, calls: list[dict]) -> dict:
        try:
            by_id = {c.get("llm_call_id"): c.get("cost_usd") or 0 for c in calls}
            for delegation in doc.get("delegations") or []:
                if "cost_usd" in (delegation.get("totals") or {}):
                    delegation["totals"]["cost_usd"] = round(sum(by_id.get(i, 0) for i in delegation["llm_call_ids"]), 6)
            return doc
        except Exception:
            logger.exception("falha ao atualizar o custo dos subagents do run %s", doc.get("run_id"))
            raise

    def _update_events(self, doc: dict, total: float | None) -> dict:
        try:
            for event in doc.get("events") or []:
                metrics = (event.get("data") or {}).get("metrics")
                if isinstance(metrics, dict) and "cost_usd" in metrics:
                    metrics["cost_usd"] = total
            return doc
        except Exception:
            logger.exception("falha ao atualizar o custo nos eventos do run %s", doc.get("run_id"))
            raise


class CostBackfill:
    """Aplica o custo a todos os runs de uma pasta de rastreamento. Parâmetros: `base_dir` (pasta com `runs/`) e
    `prices` ({modelo: preço}; None = tabela padrão)."""

    def __init__(self, base_dir: Path = DEFAULT_DIR,
                 *, prices: Mapping[str, ModelPrice | tuple[float, float]] | None = None) -> None:
        self.store = TraceStore(base_dir)
        self.calculator = RunCostCalculator(self.store, PriceTable(prices))

    def run(self, *, dry_run: bool = False) -> BackfillResult:
        """Calcula tudo primeiro; só então faz o backup e grava. `dry_run` não escreve nada."""
        try:
            result = BackfillResult()
            plans, unpriced = [], set()
            for folder in sorted(p for p in (self.store.base_dir / "runs").glob("*") if p.is_dir()):
                result.scanned += 1
                try:
                    plan = self.calculator.calculate(folder.name, unpriced)
                except Exception:
                    result.failed.append(folder.name)
                    continue
                if plan is not None:
                    plans.append(plan)
            result.unpriced_models = sorted(unpriced)
            if plans and not dry_run:
                result.backup_dir = self._backup()
                plans = [plan for plan in plans if self._write(plan, result)]
                self._update_sessions({p.files["run.json"].get("session_id") for p in plans})
            result.updated = len(plans)
            result.total_cost_usd = sum(p.added_usd for p in plans)
            return result
        except Exception:
            logger.exception("falha ao preencher o custo em %s", self.store.base_dir)
            raise

    def _backup(self) -> Path:
        try:
            base = self.store.base_dir
            target = base.with_name(f"{base.name}-backup-{time.strftime('%Y%m%d-%H%M%S')}")
            shutil.copytree(base, target)
            logger.info("backup em %s", target)
            return target
        except Exception:
            logger.exception("falha ao fazer o backup de %s: nada foi alterado", self.store.base_dir)
            raise

    def _write(self, plan: RunCosts, result: BackfillResult) -> bool:
        try:
            run = plan.files["run.json"]
            for name, content in plan.files.items():
                if name == "run.json":
                    continue
                size = self.store.write_json(self.store.run_dir(plan.run_id) / name, content)
                if name in (run.get("files") or {}):
                    run["files"][name]["bytes"] = size
            self.store.write_json(self.store.run_dir(plan.run_id) / "run.json", run)
            self.store.upsert_index(run["index_entry"], iso(time.time()))
            logger.info("run %s: US$ %.6f", plan.run_id, plan.added_usd)
            return True
        except Exception:
            logger.exception("falha ao gravar o run %s", plan.run_id)
            result.failed.append(plan.run_id)
            return False

    def _update_sessions(self, session_ids: set[str | None]) -> None:
        try:
            doc = self.store.read_json(self.store.sessions_path)
            if not isinstance(doc, dict):
                logger.info("sem sessions.json para atualizar")
                return
            runs = (self.store.read_json(self.store.index_path) or {}).get("runs", [])
            for session_id in session_ids:
                session = (doc.get("sessions") or {}).get(session_id)
                if session:
                    session["totals"]["cost_usd"] = round(
                        sum(r.get("cost_usd") or 0 for r in runs if r.get("session_id") == session_id), 6)
            doc["updated_at"] = iso(time.time())
            self.store.write_json(self.store.sessions_path, doc)
        except Exception:
            logger.exception("falha ao atualizar o custo das sessões")
            raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Preenche o custo dos runs já gravados.")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DIR, help="pasta do rastreamento")
    parser.add_argument("--dry-run", action="store_true", help="só mostra o que mudaria")
    parser.add_argument("--quiet", action="store_true", help="esconde o log info")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.WARNING if args.quiet else logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    if not (args.data_dir / "runs").is_dir():
        logger.error("pasta sem runs/: %s", args.data_dir)
        return 1
    try:
        result = CostBackfill(args.data_dir).run(dry_run=args.dry_run)
    except Exception:
        logger.error("o preenchimento não terminou")
        return 1
    print(f"runs lidos: {result.scanned}")
    print(f"runs {'a atualizar' if args.dry_run else 'atualizados'}: {result.updated}")
    print(f"custo preenchido: US$ {result.total_cost_usd:.6f}")
    print(f"modelos sem preço: {', '.join(result.unpriced_models) or 'nenhum'}")
    print(f"runs com falha: {', '.join(result.failed) or 'nenhum'}")
    print(f"backup: {result.backup_dir or '—'}")
    return 1 if result.failed else 0


if __name__ == "__main__":
    sys.exit(main())
