# Tooling

## Task runner

We use [Task](https://taskfile.dev) as a simple command runner. After installing
Task, run `task --list` to see what is available.

Common commands:
```
task install      # uv sync + install pre-commit hooks
task dev          # run dev server with hot reload
task test         # run the test suite
task format       # auto-format with ruff
task lint         # check style without fixing
task typecheck    # run mypy
task docker:up    # start Redis + MinIO locally
```

## Code style (ruff)

We use [ruff](https://docs.astral.sh/ruff/) for both linting and formatting.
Config is in `pyproject.toml`:

```toml
[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "I", "B"]
```

Rules we care about:
- **E/F**: standard pycodestyle and pyflakes errors
- **I**: import sorting
- **B**: bugbear (common mistakes)

That is it. We do not enable every rule - just the ones that catch real problems.

## Type checking (mypy)

Strict mypy in src/, not in tests. Run with `task typecheck` or `uv run mypy src/`.

If you add a new external library, you may need to add `ignore_missing_imports = true`
for that module or add it to the pre-commit mypy `additional_dependencies` list.

## Pre-commit hooks

Pre-commit runs ruff and mypy on every commit. Install with:
```
uv run pre-commit install
```

On each commit it will:
1. Auto-fix import order and style with ruff
2. Run mypy on the staged files

If mypy fails the commit is blocked. Fix the errors and try again.
