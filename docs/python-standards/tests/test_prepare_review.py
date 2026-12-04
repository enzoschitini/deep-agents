import subprocess
from pathlib import Path

import pytest

from scripts.preparar_revisao import main


def git(raiz: Path, *argumentos: str) -> None:
    subprocess.run(["git", *argumentos], cwd=raiz, check=True)  # noqa: S603, S607


@pytest.fixture
def repositorio(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "docs" / "padroes").mkdir(parents=True)
    (tmp_path / "AGENTS.md").write_text("REGRAS-GERAIS", encoding="utf-8")
    (tmp_path / "docs" / "revisao.md").write_text("COMO-REVISAR", encoding="utf-8")
    (tmp_path / "docs" / "padroes" / "a.md").write_text("TEMA-A", encoding="utf-8")
    (tmp_path / "app.py").write_text("VALOR = 1\n", encoding="utf-8")
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "teste@example.com")
    git(tmp_path, "config", "user.name", "Teste")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "inicial")
    git(tmp_path, "switch", "-qc", "tarefa")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def gerado(raiz: Path) -> str:
    return (raiz / "revisao.md").read_text(encoding="utf-8")


def test_inclui_padrao_commits_mudancas_locais_e_arquivos_novos(
    repositorio: Path,
) -> None:
    (repositorio / "app.py").write_text("VALOR = 2\n", encoding="utf-8")
    git(repositorio, "commit", "-qam", "muda valor")
    (repositorio / "app.py").write_text("VALOR = 3\n", encoding="utf-8")
    (repositorio / "novo.py").write_text("NOVO = True\n", encoding="utf-8")

    assert main([]) == 0

    texto = gerado(repositorio)
    for esperado in ("REGRAS-GERAIS", "COMO-REVISAR", "TEMA-A"):
        assert esperado in texto
    assert "+VALOR = 3" in texto
    assert "+NOVO = True" in texto


def test_arquivos_sensiveis_ficam_de_fora(repositorio: Path) -> None:
    (repositorio / ".env").write_text("TOKEN=nao-vazar\n", encoding="utf-8")
    (repositorio / "chave.pem").write_text("nao-vazar\n", encoding="utf-8")
    git(repositorio, "add", "chave.pem")
    (repositorio / "app.py").write_text("VALOR = 2\n", encoding="utf-8")

    assert main([]) == 0

    assert "nao-vazar" not in gerado(repositorio)


def test_sem_alteracao_nao_gera_arquivo(repositorio: Path) -> None:
    assert main([]) == 1
    assert not (repositorio / "revisao.md").exists()


def test_rodar_de_novo_nao_inclui_a_saida_anterior(repositorio: Path) -> None:
    (repositorio / "app.py").write_text("VALOR = 2\n", encoding="utf-8")
    main([])
    main([])

    assert gerado(repositorio).count("REGRAS-GERAIS") == 1


def test_base_inexistente_avisa_sem_gerar_arquivo(repositorio: Path) -> None:
    assert main(["--base", "nao-existe"]) == 2
    assert not (repositorio / "revisao.md").exists()
