"""WorkspaceAccess: acesso do agente ao disco real, confinado à pasta de workspace dele.

Duas camadas de proteção (a doc recomenda as duas):
  1. backend   → `FilesystemBackend(virtual_mode=True)` montado em `/workspace/`: o agente só enxerga o
                 workspace; `..`, `~` e caminhos absolutos fora dele são bloqueados.
  2. permissões → `FilesystemPermission` (primeira regra que casa vale; sem match a operação é PERMITIDA,
                 por isso o `deny /**` final). Valem só para as tools de arquivo (ls, read_file, glob,
                 grep, write_file, edit_file, delete); não há tool de shell (`execute`) no agente.

Atenção: o glob do deepagents NÃO casa dotfiles com `**` (`/**` não cobre `/workspace/.env`), então os
dotfiles têm regras explícitas, antes de tudo.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from deepagents.backends import FilesystemBackend
from deepagents.middleware.filesystem import FilesystemPermission

from deep_agents.harness.paths import CODE_DIRS

_RW = ["read", "write"]


class WorkspaceAccess:
    """Disco do agente. Parâmetros: `root` (pasta montada) e `protected` (pastas de código sem escrita).

    No Windows um arquivo também atende por outros nomes (ponto ou espaço no fim, fluxo `::`, nome curto `~1`),
    que escapam das outras regras: `ALIAS_PATTERNS` nega esses nomes no workspace."""

    MOUNT = "/workspace/"                # caminho virtual do workspace
    # Caminhos internos do deepagents (resultados grandes, histórico) vivem no StateBackend e o agente
    # precisa lê-los; ficam fora do workspace mas liberados para leitura.
    INTERNAL_READ = ("/large_tool_results/**", "/conversation_history/**")
    # `/workspace/**` não casa a própria pasta (`/workspace`) nem a raiz: sem estas duas o `ls` de orientação
    # é negado e o agente conclui que não tem permissão. Os resultados do ls/glob/grep seguem filtrados
    # pelas regras, então listar `/` só mostra o que é permitido.
    LISTING_ONLY = ("/", MOUNT.rstrip("/"))
    # Segredos: negados em qualquer lugar, leitura e escrita. `.*` cobre .env, .git, .venv…
    SECRET_PATHS = ("/**/.*", "/**/.*/**", "/**/*.key", "/**/*.pem")
    # Somente leitura em qualquer lugar: código Python. As pastas das camadas entram por `protected`.
    READ_ONLY_PATHS = ("/**/*.py",)
    ALIAS_PATTERNS = ("*.", "* ", "*:*", "*~[0-9]*")

    def __init__(self, root: Path, protected: Sequence[Path] = CODE_DIRS) -> None:
        self.root = Path(root)
        self.protected = tuple(protected)

    @property
    def backend(self) -> FilesystemBackend:
        """Disco real sob `root`, com `virtual_mode=True` (sem isso `root_dir` não protege nada)."""
        return FilesystemBackend(root_dir=self.root, virtual_mode=True)

    def permissions(self, read_only_mounts: Sequence[str] = ()) -> list[FilesystemPermission]:
        """Regras na ordem de avaliação. `read_only_mounts` são montagens (ex.: `/prompts/`) só de leitura."""
        mounts = [f"{m.rstrip('/')}/**" for m in read_only_mounts]
        aliases = [f"{self.MOUNT}**/{name}{tail}" for name in self.ALIAS_PATTERNS for tail in ("", "/**")]
        return [
            FilesystemPermission(operations=_RW, paths=[*self.SECRET_PATHS, *aliases], mode="deny"),
            FilesystemPermission(operations=["write"], paths=[*mounts, *self.READ_ONLY_PATHS, *self._protected_paths()],
                                 mode="deny"),
            FilesystemPermission(operations=["read"], paths=[*mounts, *self.INTERNAL_READ, *self.LISTING_ONLY], mode="allow"),
            FilesystemPermission(operations=_RW, paths=[f"{self.MOUNT}**"], mode="allow"),
            FilesystemPermission(operations=_RW, paths=["/**"], mode="deny"),
        ]

    def _protected_paths(self) -> list[str]:
        """Caminhos virtuais das pastas protegidas que ficam dentro do workspace (a pasta e tudo sob ela)."""
        root = self.root.resolve()
        found: list[str] = []
        for folder in self.protected:
            target = Path(folder).resolve()
            if target != root and target.is_relative_to(root):
                virtual = f"{self.MOUNT}{target.relative_to(root).as_posix()}"
                found += [virtual, f"{virtual}/**"]
        return found
