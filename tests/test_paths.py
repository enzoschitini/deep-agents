"""Os caminhos do projeto saem de um só lugar e os dados locais ficam em `local_database/`, fora de `src`."""
from pathlib import Path

from src.harness import paths

REPO = Path(__file__).resolve().parents[1]


def test_package_and_local_database_dirs():
    assert paths.REPO_ROOT == REPO
    assert paths.PACKAGE_DIR == REPO / "src"
    assert paths.LOCAL_DATABASE_DIR == REPO / "local_database"
    assert not hasattr(paths, "DATA_DIR")


def test_code_dirs_are_the_layers():
    assert paths.CODE_DIRS == tuple(REPO / "src" / name for name in ("storage", "harness", "agents", "applications", "frontend"))


def test_tracing_default_folder_stays_under_local_database():
    from src.harness.tracing.options import DEFAULT_DIR

    assert DEFAULT_DIR == paths.LOCAL_DATABASE_DIR / "tracing"


def test_agent_workspace_lives_inside_local_database():
    assert paths.WORKSPACE_DIR == paths.LOCAL_DATABASE_DIR / "workspace"


def test_default_storage_points_to_local_database():
    from src.storage.factory import Storage, StorageSettings

    storage = Storage.open(StorageSettings())

    assert storage.tracing_dir == paths.LOCAL_DATABASE_DIR / "tracing"


def test_local_database_is_ignored_by_git():
    lines = (REPO / ".gitignore").read_text(encoding="utf-8").splitlines()

    assert "/local_database/" in lines
