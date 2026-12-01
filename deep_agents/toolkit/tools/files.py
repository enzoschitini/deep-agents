"""Tool que mostra ao usuário, como anexo, um arquivo que já existe no `/workspace/`."""

from __future__ import annotations

import logging
from typing import Callable

from deep_agents.attachments.paths import PACKAGE_DIR, resolve
from deep_agents.toolkit.tools.base import ToolGroup

WORKSPACE_ROOT = PACKAGE_DIR

logger = logging.getLogger(__name__)


def attach_file(path: str) -> str:
    """Anexa à conversa um arquivo existente em /workspace/ para o usuário visualizar (HTML, TXT, CSV, PDF ou Word).

    O conteúdo NÃO volta para você. Arquivos criados ou editados nesta resposta já são anexados sozinhos:
    use só para um arquivo que já existia.

    Args:
        path: caminho completo, começando por /workspace/.
    """
    try:
        name = resolve(path, WORKSPACE_ROOT).name
        return f"Arquivo {name} anexado à conversa para o usuário."
    except ValueError as error:
        return f"Não foi possível anexar {path}: {error}"
    except Exception:
        logger.exception("falha ao anexar %s", path)
        return f"Não foi possível anexar {path}: erro inesperado"


class FileTools(ToolGroup):
    """Grupo `files`: ações sobre arquivos voltadas ao usuário."""

    name = "files"

    def tools(self) -> dict[str, Callable]:
        """Tools do grupo, por nome."""
        return {"attach_file": attach_file}
