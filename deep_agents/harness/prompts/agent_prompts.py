"""AgentPrompts: gestão dos prompts de um agente. Os textos vêm do `PromptSpec`.

Esconde do builder onde ficam os arquivos e como são ligados ao Deep Agents:
  - system_prompt  → `spec.system_prompt` + o bloco da data de hoje
  - memory_files   → caminhos virtuais dos .md de rules/ (parâmetro memory=)
  - skills         → pasta skills/ (parâmetro skills=; o agente lê o SKILL.md sob demanda)
  - backend        → monta a pasta de prompts em /prompts/ e o workspace em /workspace/ (WorkspaceAccess)
  - permissions    → /prompts/ só leitura, /workspace/ leitura+escrita, o resto negado (ver workspace.py)

Teste (sem custo): `uv run --with pytest python -m pytest tests/test_prompts.py tests/test_agents.py`.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend
from deepagents.middleware.filesystem import FilesystemPermission

from deep_agents.harness.prompts.workspace import WorkspaceAccess
from deep_agents.harness.spec import PromptSpec

# Nomes em português escritos à mão: `strftime` depende do locale da máquina (no Windows costuma vir em inglês).
_WEEKDAYS = ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo")
_MONTHS = (
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)


def format_today(now: datetime | None = None) -> str:
    """Data por extenso e em ISO, ex.: "domingo, 22 de novembro de 2026 (2026-11-22)"."""
    now = now or datetime.now()
    return f"{_WEEKDAYS[now.weekday()]}, {now.day} de {_MONTHS[now.month - 1]} de {now.year} ({now:%Y-%m-%d})"


class AgentPrompts:
    """Prompts de um agente. Parâmetros: `spec` (textos e pasta) e `workspace` (acesso ao disco)."""

    MOUNT = "/prompts/"        # caminho virtual onde a pasta de prompts aparece para o agente
    RULES_DIR = "rules"        # subpasta com os .md (ordem alfabética: 01_, 02_…)
    SKILLS_DIR = "skills"      # subpasta com uma pasta por skill (<nome>/SKILL.md)

    def __init__(self, spec: PromptSpec, workspace: WorkspaceAccess) -> None:
        self.spec = spec
        self.root = Path(spec.root)
        self.workspace = workspace

    @property
    def system_prompt(self) -> str:
        """Texto do agente + a data de hoje (calculada a cada montagem, inclusive após trocar de modelo)."""
        return self.spec.system_prompt + self.spec.today_prompt.format(today=format_today())

    @property
    def memory_files(self) -> list[str]:
        """Caminhos virtuais dos arquivos de regras, na ordem em que são carregados; vazio sem a pasta."""
        rules = sorted((self.root / self.RULES_DIR).glob("*.md"))
        return [f"{self.MOUNT}{self.RULES_DIR}/{p.name}" for p in rules]

    @property
    def skills(self) -> list[str]:
        """Pasta-fonte de skills no caminho virtual; vazio se o agente não tiver a pasta."""
        return [f"{self.MOUNT}{self.SKILLS_DIR}/"] if (self.root / self.SKILLS_DIR).is_dir() else []

    @property
    def backend(self) -> CompositeBackend:
        """Estado em memória, mais as montagens `/prompts/` e `/workspace/`."""
        return CompositeBackend(
            default=StateBackend(),
            routes={
                self.MOUNT: FilesystemBackend(root_dir=self.root, virtual_mode=True),
                self.workspace.MOUNT: self.workspace.backend,
            },
        )

    @property
    def permissions(self) -> list[FilesystemPermission]:
        """/prompts/ só leitura; /workspace/ leitura e escrita; o resto negado."""
        return self.workspace.permissions(read_only_mounts=[self.MOUNT])
