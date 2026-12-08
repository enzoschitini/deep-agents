"""Caminhos do projeto. Teste (sem custo): `uv run --with pytest python -m pytest tests/test_paths.py`."""

from pathlib import Path

from src.storage.factory import LOCAL_DATABASE_DIR

PACKAGE_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = PACKAGE_DIR.parent
WORKSPACE_DIR = LOCAL_DATABASE_DIR / "workspace"
CODE_DIRS = tuple(PACKAGE_DIR / name for name in ("storage", "harness", "agents", "applications", "frontend"))
