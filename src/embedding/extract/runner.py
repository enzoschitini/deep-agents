"""Runner de teste do fluxo de extração: chama o FileContentExtractor e mostra/grava o resultado.

Nada aqui é usado pelo fluxo de produção; o extrator não conhece este arquivo.

    uv run python -m src.embedding.extract.runner                    # todos os arquivos de files_from_test
    uv run python -m src.embedding.extract.runner PASTA              # todos os arquivos de uma pasta
    uv run python -m src.embedding.extract.runner PASTA --only a.pdf # só um arquivo da pasta (--only repete)
    uv run python -m src.embedding.extract.runner ARQUIVO            # um arquivo, mostra o início
    uv run python -m src.embedding.extract.runner --out PASTA        # grava os .md aqui (padrão: não grava)

Por arquivo: caracteres, títulos, linhas de tabela e segundos; sai com código 1 se algum falhar.
Os logs seguem DEEP_AGENTS_LOG_LEVEL (padrão WARNING).
"""

import argparse
import sys
import time
from io import BytesIO
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.embedding.extract.errors import ExtractionError  # noqa: E402
from src.embedding.extract.extractor import FileContentExtractor  # noqa: E402

DEFAULT_FOLDER = _ROOT / "src/embedding/files_from_test"
PREVIEW_CHARS = 1500


def collect_files(paths: list[Path], only: list[str] | None = None) -> list[Path]:
    """Arquivos a processar: os próprios caminhos-arquivo e o conteúdo (1º nível) das pastas; `only` filtra por nome."""
    files = sorted(file for path in paths
                   for file in ([path] if path.is_file() else path.iterdir() if path.is_dir() else [])
                   if file.is_file())
    if only:
        wanted = {name.lower() for name in only}
        files = [file for file in files if file.name.lower() in wanted]
    return files


def run(paths: list[Path], only: list[str] | None = None, out: Path | None = None) -> int:
    """Extrai os arquivos e imprime um resumo; devolve o código de saída (1 se nenhum arquivo ou se algum falhou)."""
    files = collect_files(paths, only)
    if not files:
        print("nenhum arquivo encontrado")
        return 1
    if out:
        out.mkdir(parents=True, exist_ok=True)
    failures = 0
    for file in files:
        started = time.perf_counter()
        try:
            content = FileContentExtractor(BytesIO(file.read_bytes()), file.suffix).extract()["file_content"]
        except (ExtractionError, OSError) as error:
            failures += 1
            print(f"{file.name:<48} FALHOU: {type(error).__name__}: {error}")
            continue
        lines = content.splitlines()
        headings = sum(1 for line in lines if line.startswith("#") and line.lstrip("#").startswith(" "))
        table_rows = sum(1 for line in lines if line.startswith("|"))
        print(f"{file.name:<48} {len(content):>9,} caracteres  {headings:>4} títulos  "
              f"{table_rows:>6} linhas de tabela  {time.perf_counter() - started:>6.1f} s")
        if out:
            try:
                (out / f"{file.stem}.md").write_text(content, encoding="utf-8")
            except OSError as error:
                failures += 1
                print(f"{file.name:<48} FALHOU ao gravar: {type(error).__name__}: {error}")
        if len(files) == 1:
            print("\n" + content[:PREVIEW_CHARS])
    if out:
        print(f"\nMarkdown gravado em: {out.resolve()}")
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    """Lê os argumentos, liga os logs e chama `run`."""
    from src.logging.manager import LogManager

    parser = argparse.ArgumentParser(description="Testa a extração de arquivos para Markdown.")
    parser.add_argument("paths", nargs="*", type=Path, default=[DEFAULT_FOLDER], help="arquivos ou pastas")
    parser.add_argument("--only", action="append", metavar="NOME",
                        help="processa só o arquivo com esse nome (pode repetir)")
    parser.add_argument("--out", type=Path, default=None, help="pasta onde gravar um .md por arquivo")
    arguments = parser.parse_args(argv)
    LogManager().setup()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    return run(arguments.paths, arguments.only, arguments.out)


if __name__ == "__main__":
    raise SystemExit(main())
