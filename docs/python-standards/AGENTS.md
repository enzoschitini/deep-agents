# AGENTS.md

<!-- Fill in what is between <> and delete what does not apply to the project. -->

<What the project does, for whom, and what its entry points are.>

## Before finishing a change

```bash
pre-commit run --all-files
mypy .
pytest
```

Formatting, lint, types and coverage are defined in `pyproject.toml`.

## Always

- Change only what the task asks for.
- Secrets come from environment variables.
- New or fixed behavior comes with a test.
- A change to a public contract, database or environment variable is flagged in the PR.

## Read according to the change

| If you touch | Read |
|---|---|
| any Python code | `docs/standards/code.md` |
| exceptions, logs or monitoring | `docs/standards/errors-and-logs.md` |
| user input, authentication, secrets, files or dependencies | `docs/standards/security.md` |
| database, HTTP, queues, cron, async or configuration | `docs/standards/data-and-integrations.md` |
| tests or behavior | `docs/standards/testing.md` |
| commits and PRs | `docs/standards/git-and-pr.md` |

To review a change, follow `docs/review.md`.
