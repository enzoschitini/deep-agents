"""Textos que valem só para um turno (preferências do usuário e contexto escolhido por ele) no system prompt."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest
from langchain_core.messages import SystemMessage
from langgraph.config import get_config

CONFIG_KEY = "user_instructions"
CONTEXT_KEY = "turn_context"
HEADING = "## Preferências do usuário\nSiga estas preferências nas respostas, sem citá-las:\n\n"

logger = logging.getLogger(__name__)


class UserInstructionsMiddleware(AgentMiddleware):
    """Acrescenta ao system prompt os textos `user_instructions` e `turn_context` de `config["configurable"]`."""

    def wrap_model_call(self, request: ModelRequest, handler: Callable[[ModelRequest], Any]) -> Any:
        """Versão síncrona."""
        return handler(self._apply(request))

    async def awrap_model_call(self, request: ModelRequest, handler: Callable[[ModelRequest], Awaitable[Any]]) -> Any:
        """Versão assíncrona."""
        return await handler(self._apply(request))

    def _apply(self, request: ModelRequest) -> ModelRequest:
        """Devolve o pedido com os textos do turno anexados; em caso de erro, devolve o original."""
        try:
            configurable = get_config().get("configurable", {})
            instructions = str(configurable.get(CONFIG_KEY) or "").strip()
            context = str(configurable.get(CONTEXT_KEY) or "").strip()
            added = [part for part in (context, f"{HEADING}{instructions}" if instructions else "") if part]
            if not added:
                return request
            current = request.system_message
            blocks = list(current.content_blocks) if current is not None else []
            blocks.extend({"type": "text", "text": f"\n\n{part}"} for part in added)
            return request.override(system_message=SystemMessage(content=blocks))
        except Exception:
            logger.exception("failed to apply the texts of this turn")
            return request
