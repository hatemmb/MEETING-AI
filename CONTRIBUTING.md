# Contributing

Thanks for working on **Meeting AI Services**. This guide covers the branch model,
naming conventions, and the local checks every change must pass before it is merged.

## Getting started

```bash
uv sync                     # create .venv and install all deps (incl. dev group)
uv run pre-commit install   # enable the lint/format/type hooks on commit
```

Run the full check suite locally before opening a pull request:

```bash
task test        # uv run python -m pytest  — all tests, no external services
task lint        # ruff check
task typecheck   # mypy (strict)
task format      # ruff format + import sort
```

> Use `uv run python -m pytest` (this is what `task test` runs). Avoid bare
> `pytest`, which can resolve to a stale console-script shim on some machines.

## Branch model

We keep three long-lived environment branches plus `main`:

| Branch  | Purpose                                              | Deploys to   |
|---------|-----------------------------------------------------|--------------|
| `main`  | Canonical, always-releasable history (default branch) | —            |
| `prod`  | What is currently running in production             | Production   |
| `stage` | Pre-production validation / QA                      | Staging      |
| `dev`   | Active integration branch; features land here first | Development  |

**Flow:** branch off `dev` → open PR into `dev` → promote `dev` → `stage` →
`stage` → `main`/`prod` once validated. Never commit directly to `main` or `prod`.

## Branch naming

Create every working branch from `dev`, prefixed by the type of change:

| Change type        | Prefix       | Example                          |
|--------------------|--------------|----------------------------------|
| New feature        | `feat/`      | `feat/speaker-diarization`       |
| Bug fix            | `fix/`       | `fix/webhook-retry-timeout`      |
| Refactor (no behaviour change) | `refactor/` | `refactor/extract-redis-queue` |

```bash
git checkout dev
git pull
git checkout -b feat/short-description
```

## Commit messages

Use [Conventional Commits](https://www.conventionalcommits.org/): a short
imperative summary, optionally scoped.

```
feat(asr): add language hint to OpenRouter transcription
fix(ingestion): reject audio URLs that resolve to private IPs
refactor(nlp): split summariser prompt building into its own module
```

Keep messages meaningful — avoid `fix`, `update`, `wip`, or `stuff`.

## Pull requests

- Target `dev` (unless you are promoting an environment branch).
- Ensure `task test`, `task lint`, and `task typecheck` all pass.
- Describe **what** changed and **why**; link any related issue.
- Keep PRs focused — one logical change per PR.

## Code style

- Python 3.11+, fully type-annotated; mypy runs in `strict` mode.
- Formatting and import order are enforced by `ruff` (line length 100).
- Follow the existing hexagonal layout: `domain/` (pure logic), `ports/`
  (interfaces), `adapters/` (I/O), `application/` (workers/services).
- Never commit secrets. Copy `.env.example` to `.env` for local config;
  `.env` is git-ignored.
