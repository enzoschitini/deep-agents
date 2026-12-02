"""Os caminhos do projeto saem de um só lugar e os dados continuam onde sempre estiveram."""
from pathlib import Path

from src.harness import paths

REPO = Path(__file__).resolve().parents[1]


def test_package_and_data_dirs_point_to_the_same_places_as_before():
    assert paths.REPO_ROOT == REPO
    assert paths.PACKAGE_DIR == REPO / "src"
    assert paths.DATA_DIR == REPO / "src" / "data"


def test_code_dirs_are_the_layers():
    assert paths.CODE_DIRS == tuple(REPO / "src" / name for name in ("harness", "agents", "applications", "frontend"))


def test_tracing_default_folder_stays_under_data():
    from src.harness.tracing.options import DEFAULT_DIR

    assert DEFAULT_DIR == paths.DATA_DIR / "tracing"


def test_agent_workspace_lives_inside_data():
    assert paths.WORKSPACE_DIR == paths.DATA_DIR / "workspace"
