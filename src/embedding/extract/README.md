# extract

Turns a file (PDF, DOCX, HTML, TXT, MD, CSV/TSV, XLSX/XLS/XML, PPTX, JSON) into formatted Markdown for embedding.

## Usage in code

```python
from io import BytesIO
from src.embedding.extract.extractor import FileContentExtractor

result = FileContentExtractor(BytesIO(data), "pdf").extract()
result["file_content"]  # the Markdown
```

The extension can have a leading dot and any case. `.doc` and `.ppt` are refused with a hint to save as `.docx` / `.pptx`.
Errors: `UnsupportedFormatError` (unknown format) and `ConversionError` (file can't be read), both in `errors.py`.

## Files

| File | Role |
|---|---|
| `extractor.py` | The library. Picks a converter by extension. No CLI, no test code. |
| `converters/` | One converter per format: `convert(bytes) -> Markdown`. |
| `common/` | Shared helpers (Markdown tables, text cleanup). |
| `errors.py` | Exceptions. |
| `runner.py` | Manual test runner. Calls the extractor on files and prints a summary. Not used in production. |

## Test commands

Run from the repository root.

```powershell
# Extract every file in src/embedding/files_from_test
uv run python -m src.embedding.extract.runner

# Extract every file in a folder
uv run python -m src.embedding.extract.runner C:\my\folder

# Extract only one file of a folder (--only can be repeated)
uv run python -m src.embedding.extract.runner C:\my\folder --only contract.docx

# Extract a single file and print the first 1500 characters
uv run python -m src.embedding.extract.runner C:\my\folder\a.pdf

# Also save one .md per file in a folder (by default nothing is written)
uv run python -m src.embedding.extract.runner --out C:\temp\md

# Automated tests (offline)
uv run --with pytest python -m pytest tests/test_extract.py
```

The runner prints, per file: characters, headings, table rows and seconds. It exits with code 1 if any file fails
or no file is found.

Logs follow `DEEP_AGENTS_LOG_LEVEL` (default `WARNING`). To see them: `$env:DEEP_AGENTS_LOG_LEVEL="INFO"`.
File contents are never logged.
