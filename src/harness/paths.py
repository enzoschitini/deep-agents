"""Caminhos do projeto. Teste (sem custo): `uv run --with pytest python -m pytest tests/test_paths.py`."""

from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = PACKAGE_DIR.parent
LOCAL_DATABASE_DIR = REPO_ROOT / "local_database"
WORKSPACE_DIR = LOCAL_DATABASE_DIR / "workspace"
CODE_DIRS = tuple(PACKAGE_DIR / name for name in ("harness", "agents", "applications", "frontend"))
