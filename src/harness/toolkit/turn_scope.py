"""O que o usuário escolheu para um turno e que as tools precisam saber, levado em config["configurable"].

Como testar, na raiz do repositório: `uv run --with pytest python -m pytest tests/test_vector_db_tool.py`.
"""

import logging

from langgraph.config import get_config

KNOWLEDGE_BASES_KEY = "knowledge_base_ids"

logger = logging.getLogger(__name__)


def selected_knowledge_bases() -> list[str]:
    """Ids das bases marcadas neste turno; vazio sem marcação ou fora de um agente em execução."""
    try:
        values = get_config().get("configurable", {}).get(KNOWLEDGE_BASES_KEY) or []
        return [str(value) for value in values]
    except RuntimeError:
        return []
    except Exception:
        logger.exception("failed to read the selected knowledge bases")
        raise
