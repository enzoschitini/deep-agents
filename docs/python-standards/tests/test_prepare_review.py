import subprocess
from pathlib import Path

import pytest

from scripts.prepare_review import main


def git(root: Path, *arguments: str) -> None:
    subprocess.run(["git", *arguments], cwd=root, check=True)  # noqa: S603, S607


@pytest.fixture
def repository(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "docs" / "standards").mkdir(parents=True)
    (tmp_path / "AGENTS.md").write_text("GENERAL-RULES", encoding="utf-8")
    (tmp_path / "docs" / "review.md").write_text("HOW-TO-REVIEW", encoding="utf-8")
    (tmp_path / "docs" / "standards" / "a.md").write_text("TOPIC-A", encoding="utf-8")
    (tmp_path / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "test@example.com")
    git(tmp_path, "config", "user.name", "Test")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "initial")
    git(tmp_path, "switch", "-qc", "task")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def generated(root: Path) -> str:
    return (root / "review.md").read_text(encoding="utf-8")


def test_includes_standard_commits_local_changes_and_new_files(
    repository: Path,
) -> None:
    (repository / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
    git(repository, "commit", "-qam", "change value")
    (repository / "app.py").write_text("VALUE = 3\n", encoding="utf-8")
    (repository / "new.py").write_text("NEW = True\n", encoding="utf-8")

    assert main([]) == 0

    text = generated(repository)
    for expected in ("GENERAL-RULES", "HOW-TO-REVIEW", "TOPIC-A"):
        assert expected in text
    assert "+VALUE = 3" in text
    assert "+NEW = True" in text


def test_sensitive_files_are_left_out(repository: Path) -> None:
    (repository / ".env").write_text("TOKEN=do-not-leak\n", encoding="utf-8")
    (repository / "key.pem").write_text("do-not-leak\n", encoding="utf-8")
    git(repository, "add", "key.pem")
    (repository / "app.py").write_text("VALUE = 2\n", encoding="utf-8")

    assert main([]) == 0

    assert "do-not-leak" not in generated(repository)


def test_no_change_generates_no_file(repository: Path) -> None:
    assert main([]) == 1
    assert not (repository / "review.md").exists()


def test_running_again_does_not_include_the_previous_output(
    repository: Path,
) -> None:
    (repository / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
    main([])
    main([])

    assert generated(repository).count("GENERAL-RULES") == 1


def test_missing_base_warns_without_generating_file(repository: Path) -> None:
    assert main(["--base", "does-not-exist"]) == 2
    assert not (repository / "review.md").exists()
