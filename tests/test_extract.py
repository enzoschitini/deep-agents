"""Testes da fachada FileContentExtractor (offline, bytes montados em memória) e do runner (runner.py)."""

from io import BytesIO

import pytest

from src.embedding.extract.errors import ConversionError, UnsupportedFormatError
from src.embedding.extract.extractor import FileContentExtractor
from src.embedding.extract.runner import collect_files, run


def test_markdown_contract_and_extension_with_dot_and_case():
    data = BytesIO("# Título\r\n\r\n\r\n\r\ntexto  \r\n".encode())
    data.read()  # a fachada deve ler desde o início
    assert FileContentExtractor(data, ".MD").extract() == {"file_content": "# Título\n\ntexto\n"}


def test_csv_becomes_table():
    content = FileContentExtractor(BytesIO(b"a;b\n1;2\n"), "csv").extract()["file_content"]
    assert content.startswith("| a | b |")


@pytest.mark.parametrize("extension, hint", [("doc", ".docx"), ("ppt", ".pptx"), ("exe", "formato não suportado")])
def test_unsupported_formats_refused_with_hint(extension, hint):
    with pytest.raises(UnsupportedFormatError, match=hint):
        FileContentExtractor(BytesIO(b""), extension)


def test_invalid_json_is_conversion_error():
    with pytest.raises(ConversionError):
        FileContentExtractor(BytesIO(b"{quebrado"), "json").extract()


def test_runner_folder_single_file_and_only(tmp_path, capsys):
    (tmp_path / "a.md").write_text("# A\n\ntexto", encoding="utf-8")
    (tmp_path / "b.csv").write_text("x;y\n1;2\n", encoding="utf-8")
    assert [f.name for f in collect_files([tmp_path])] == ["a.md", "b.csv"]
    assert [f.name for f in collect_files([tmp_path], only=["B.CSV"])] == ["b.csv"]

    out = tmp_path / "out"
    assert run([tmp_path], out=out) == 0
    assert (out / "a.md").read_text(encoding="utf-8").startswith("# A")
    assert (out / "b.md").exists()

    assert run([tmp_path], only=["a.md"]) == 0
    assert "a.md" in capsys.readouterr().out


def test_runner_reports_failure_and_missing(tmp_path, capsys):
    (tmp_path / "ruim.json").write_text("{quebrado", encoding="utf-8")
    assert run([tmp_path]) == 1
    assert "FALHOU" in capsys.readouterr().out
    assert run([tmp_path], only=["nao_existe.pdf"]) == 1
