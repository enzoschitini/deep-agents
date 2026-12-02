"""Tool que mostra ao usuário, como anexo, um arquivo que já existe no `/workspace/`."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable

from deep_agents.harness.attachments.paths import resolve
from deep_agents.harness.toolkit.base import ToolGroup
from deep_agents.harness.toolkit.side_channel import SideChannel

logger = logging.getLogger(__name__)


class FileTools(ToolGroup):
    """Grupo `files`: ações sobre arquivos voltadas ao usuário. `root` é a pasta montada em `/workspace/`."""

    name = "files"

    def __init__(self, channel: SideChannel, root: Path) -> None:
        super().__init__(channel)
        self.root = Path(root)

    def tools(self) -> dict[str, Callable]:
        """Tools do grupo, por nome."""
        return {"attach_file": self.attach_file}

    def attach_file(self, path: str) -> str:
        """Anexa à conversa um arquivo existente em /workspace/ para o usuário visualizar (HTML, TXT, CSV, PDF ou Word).

        O conteúdo NÃO volta para você. Arquivos criados ou editados nesta resposta já são anexados sozinhos:
        use só para um arquivo que já existia.

        Args:
            path: caminho completo, começando por /workspace/.
        """
        try:
            name = resolve(path, self.root).name
            return f"Arquivo {name} anexado à conversa para o usuário."
        except ValueError as error:
            return f"Não foi possível anexar {path}: {error}"
        except Exception:
            logger.exception("falha ao anexar %s", path)
            return f"Não foi possível anexar {path}: erro inesperado"
