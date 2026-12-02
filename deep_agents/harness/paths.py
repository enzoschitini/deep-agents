"""Caminhos do projeto. Teste (sem custo): `uv run --with pytest python -m pytest tests/test_paths.py`."""

from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = PACKAGE_DIR.parent
DATA_DIR = PACKAGE_DIR / "data"
CODE_DIRS = tuple(PACKAGE_DIR / name for name in ("harness", "agents", "applications", "frontend"))
