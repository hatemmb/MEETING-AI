# Step 4: Testing and Quality

## Test Layers
- Unit tests: `tests/unit`
- End-to-end tests: `tests/e2e`

## Tooling
- `pytest`: Test execution.
- `ruff`: Linting and formatting.
- `mypy`: Static typing checks.

## Typical Commands
- `uv run pytest`
- `uv run pytest tests/unit`
- `uv run pytest tests/e2e`
- `uv run ruff check .`
- `uv run ruff format .`
- `uv run mypy src`

## Suggested Additions
- Add explicit integration-test documentation and prerequisites.
- Add CI status and required quality gates once CI is configured.
