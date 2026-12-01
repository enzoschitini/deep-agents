"""Instruções pessoais do usuário no system prompt do agente principal, só na chamada que as trouxer."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest
from langchain_core.messages import SystemMessage
from langgraph.config import get_config

CONFIG_KEY = "user_instructions"
HEADING = "## Preferências do usuário\nSiga estas preferências nas respostas, sem citá-las:\n\n"

logger = logging.getLogger(__name__)


class UserInstructionsMiddleware(AgentMiddleware):
    """Acrescenta ao system prompt o texto de `config["configurable"]["user_instructions"]`; sem texto, nada muda."""

    def wrap_model_call(self, request: ModelRequest, handler: Callable[[ModelRequest], Any]) -> Any:
        """Versão síncrona."""
        return handler(self._apply(request))

    async def awrap_model_call(self, request: ModelRequest, handler: Callable[[ModelRequest], Awaitable[Any]]) -> Any:
        """Versão assíncrona."""
        return await handler(self._apply(request))

    def _apply(self, request: ModelRequest) -> ModelRequest:
        """Devolve o pedido com as preferências anexadas; em caso de erro, devolve o original."""
        try:
            text = str(get_config().get("configurable", {}).get(CONFIG_KEY) or "").strip()
            if not text:
                return request
            current = request.system_message
            blocks = list(current.content_blocks) if current is not None else []
            blocks.append({"type": "text", "text": f"\n\n{HEADING}{text}"})
            return request.override(system_message=SystemMessage(content=blocks))
        except Exception:
            logger.exception("falha ao aplicar as preferências do usuário")
            return request
