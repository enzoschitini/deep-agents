"""Interface web local.

Rodar (as perguntas chamam o modelo, com custo): `uv run python -m deep_agents.frontend.web.server [--port 8000] [--agent laura]`
ou o botão Play; abrir o endereço impresso. Teste sem custo: acrescentar `--help`.
"""

import argparse
import logging
import sys
from pathlib import Path

# Permite rodar direto (botão Play / `python arquivo.py`): coloca a raiz do repo no sys.path.
_RAIZ = Path(__file__).resolve().parents[4]
if str(_RAIZ) not in sys.path:
    sys.path.insert(0, str(_RAIZ))

from deep_agents.agents.catalog import DEFAULT_AGENT, load_agent  # noqa: E402
from deep_agents.frontend.web.server.app import make_server  # noqa: E402
from deep_agents.frontend.web.server.chat_service import ChatService  # noqa: E402
from deep_agents.harness.runtime import AgentRuntime  # noqa: E402


def configure_logging() -> None:
    """Mostra no terminal os logs do servidor web (execuções das aplicações, erros com a causa)."""
    logger = logging.getLogger("deep_agents.frontend.web")
    if logger.handlers:
        return
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s", "%H:%M:%S"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def main(argv: list[str] | None = None) -> None:
    """Sobe o agente pedido e serve a interface até Ctrl+C."""
    parser = argparse.ArgumentParser(prog="python -m deep_agents.frontend.web.server",
                                     description="Interfaccia web per un agente (stessa memoria della CLI).")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1", help="default: solo questo computer")
    parser.add_argument("--agent", default=DEFAULT_AGENT, help=f"agente da usare (predefinito: {DEFAULT_AGENT})")
    args = parser.parse_args(argv)
    configure_logging()

    try:
        spec = load_agent(args.agent)
    except Exception as e:
        sys.exit(f"Errore nella definizione dell'agente {args.agent}: {type(e).__name__}: {e}")
    try:
        runtime = AgentRuntime.start(spec)
    except Exception as e:
        sys.exit(f"Errore nella creazione dell'agente con {spec.model.spec}: {type(e).__name__}: {e}")
    server = make_server(ChatService(runtime), args.host, args.port)
    print(f"Agente pronto ({runtime.gateway.config.spec}). Apri http://{args.host}:{args.port}  (Ctrl+C per uscire)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nArrivederci.")
    finally:
        server.server_close()


# python -m deep_agents.frontend.web.server
if __name__ == "__main__":
    main()
