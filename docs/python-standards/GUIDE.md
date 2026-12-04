# Kit guide

## Install
1. Copy the files to the repository root. Do not overwrite an existing `pyproject.toml`: merge the sections.
2. Fill in the `<>` placeholders in `AGENTS.md` and `docs/standards/code.md`, and delete the topics that do not apply.
3. Add to `.gitignore`: `review.md` and `.env`.
4. Run:

```bash
pip install -r requirements-dev.txt
pre-commit install
pre-commit autoupdate
git add .
pre-commit run --all-files
mypy .
pytest --cov
```

In an existing project, do the first cleanup in a separate PR.
If mypy reports too many errors, start by turning off `disallow_untyped_defs`.

## On every change
1. Develop on a branch.
2. Run `pre-commit run --all-files`, `mypy .` and `pytest`.
3. Run `python scripts/prepare_review.py` (use `--base develop` if applicable).
4. Open `review.md`, check that it contains no secrets or customer data, and attach it to a new conversation with Claude.
5. Resolve the findings and open the PR.

The script omits files such as `.env` and keys by **name**. A secret written inside the code is not detected by it.
Work code should only go to Claude if the company allows it.

## On GitHub
In the main branch protection, require the `quality` status before merging.

## Keeping the standard alive
An error that repeats becomes a rule. If a tool can check it, configure the tool instead of writing the rule.
