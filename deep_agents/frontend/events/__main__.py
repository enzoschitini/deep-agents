"""Despeja os eventos do streaming de uma pergunta.

Uso (chama o modelo, com custo): `uv run python -m deep_agents.frontend.events "pergunta" [--agent laura]
[--level primary|secondary|debug] [--jsonl saida.jsonl]`. Teste sem custo: `--help`.
Roda o agente real e imprime os eventos como linhas de texto; a resposta sai palavra a palavra."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_RAIZ = Path(__file__).resolve().parents[3]
if str(_RAIZ) not in sys.path:
    sys.path.insert(0, str(_RAIZ))

from deep_agents.agents.catalog import DEFAULT_AGENT, load_agent  # noqa: E402
from deep_agents.harness.runtime import AgentRuntime  # noqa: E402
from deep_agents.harness.streaming import AgentStreamer, EventKind, Phase, Visibility  # noqa: E402
from deep_agents.harness.streaming.adapters import JsonlSink  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m deep_agents.frontend.events")
    ap.add_argument("question")
    ap.add_argument("--level", choices=[v.value for v in Visibility], default="secondary")
    ap.add_argument("--jsonl", help="grava todos os eventos (JSON por linha) neste arquivo")
    ap.add_argument("--agent", default=DEFAULT_AGENT, help=f"agente da usare (predefinito: {DEFAULT_AGENT})")
    args = ap.parse_args(argv)

    try:
        runtime = AgentRuntime.start(load_agent(args.agent))
    except Exception as e:
        print(f"ERRORE: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    sinks = [JsonlSink(args.jsonl)] if args.jsonl else []
    streamer = AgentStreamer(runtime.agent, runtime.gateway, options=runtime.stream_options,
                             channel=runtime.toolkit.channel, sinks=sinks)
    limit = Visibility(args.level)
    handle = streamer.start([{"role": "user", "content": args.question}])
    try:
        for ev in handle:
            if ev.visibility > limit:
                continue
            if ev.kind is EventKind.RESPONSE and ev.phase is Phase.DELTA:
                print(ev.data.get("text", ""), end="", flush=True)
                continue
            ind = "  " * ev.depth
            print(f"\n{ind}[{ev.seq}] {ev.kind.value}/{ev.phase.value} {ev.label or ev.name or ''}", end="", flush=True)
    except KeyboardInterrupt:
        handle.cancel()
    print()
    res = handle.join()
    for sink in sinks:
        sink.close()
    if res.error:
        print(f"ERRORE: {res.error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
