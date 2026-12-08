"""Interface web local.

Rodar (as perguntas chamam o modelo, com custo): `uv run python -m src.frontend.web.server [--port 8000] [--agent laura] [--no-browser]`
ou o botão Play; a página abre sozinha no navegador. Teste sem custo: acrescentar `--help`.
"""

import argparse
import logging
import sys
import time
import webbrowser
from pathlib import Path

# Permite rodar direto (botão Play / `python arquivo.py`): coloca a raiz do repo no sys.path.
_RAIZ = Path(__file__).resolve().parents[4]
if str(_RAIZ) not in sys.path:
    sys.path.insert(0, str(_RAIZ))

from src.agents.catalog import DEFAULT_AGENT, load_agent  # noqa: E402
from src.frontend.web.server.app import make_server  # noqa: E402
from src.frontend.web.server.chat_service import ChatService  # noqa: E402
from src.harness.runtime import AgentRuntime  # noqa: E402
from src.logging import Banner, LogManager  # noqa: E402


def open_browser(url: str) -> None:
    """Abre a página no navegador padrão; se não der, o endereço impresso continua valendo."""
    try:
        if not webbrowser.open(url):
            logging.getLogger(__name__).warning("nenhum navegador foi aberto; use o endereço impresso: %s", url)
    except Exception:
        logging.getLogger(__name__).exception("falha ao abrir o navegador em %s", url)


def main(argv: list[str] | None = None) -> None:
    """Sobe o agente pedido e serve a interface até Ctrl+C."""
    parser = argparse.ArgumentParser(prog="python -m src.frontend.web.server",
                                     description="Web interface for an agent (same memory as the CLI).")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1", help="default: this computer only")
    parser.add_argument("--agent", default=DEFAULT_AGENT, help=f"agente da usare (predefinito: {DEFAULT_AGENT})")
    parser.add_argument("--no-browser", action="store_true", help="não abre a página no navegador")
    args = parser.parse_args(argv)
    logs = LogManager()
    level = logs.setup()
    log = logging.getLogger(__name__)

    log.info("loading the definition of agent %s", args.agent)
    try:
        spec = load_agent(args.agent)
    except Exception:
        log.critical("invalid definition of agent %s", args.agent, exc_info=True)
        raise SystemExit(1)
    log.info("starting agent %s with %s (memory, tools, tracing, model)", spec.id, spec.model.spec)
    began = time.perf_counter()
    try:
        runtime = AgentRuntime.start(spec)
    except Exception:
        log.critical("could not create the agent with %s", spec.model.spec, exc_info=True)
        raise SystemExit(1)
    log.info("agent %s ready in %.1f s · session %s", spec.id, time.perf_counter() - began, runtime.memory.session_id)
    try:
        server = make_server(ChatService(runtime), args.host, args.port)
    except OSError:
        log.critical("could not listen on %s:%s (is the port already in use? try --port)", args.host, args.port, exc_info=True)
        raise SystemExit(1)
    url = f"http://{args.host}:{args.port}"
    logs.show_banner(Banner("Deep Agents", subtitle="local web interface · Ctrl+C to quit", details={
        "address": url, "agent": args.agent, "model": runtime.gateway.config.spec, "logs": level,
    }))
    log.info("listening on %s", url)
    if not args.no_browser:
        open_browser(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("Ctrl+C received: shutting down")
    finally:
        server.server_close()


# python -m src.frontend.web.server
if __name__ == "__main__":
    main()
