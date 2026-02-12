# Contributing Guide

This document defines the default contribution workflow for this repository.

## Branching Strategy

Use short-lived branches created from `main`.

Branch name format:
- `feat/<ticket>-<short-name>`
- `fix/<ticket>-<short-name>`
- `hotfix/<ticket>-<short-name>`
- `chore/<short-name>`
- `docs/<short-name>`
- `refactor/<short-name>`
- `test/<short-name>`

Examples:
- `feat/NGN-23-ingestion-retry`
- `fix/NGN-41-health-timeout`
- `docs/readme-run-modes`

Rules:
- Do not commit directly to `main`.
- Keep branches focused on one change.
- Rebase regularly on top of `main`.

## Commit Messages

Follow Conventional Commits:

- `feat: add ingestion retry policy`
- `fix: handle missing s3 endpoint gracefully`
- `docs: split README run instructions`
- `refactor: isolate orchestrator state transitions`
- `test: add unit tests for ingestion service`
- `chore: update dev tooling`

Optional scope format:
- `feat(ingestion): add retry policy`
- `fix(api): validate empty meeting name`

## Local Workflow

1. Update local `main`:
   ```bash
   git checkout main
   git pull origin main
   ```
2. Create feature/fix branch:
   ```bash
   git checkout -b feat/NGN-23-ingestion-retry
   ```
3. Implement change and commit in small logical units:
   ```bash
   git add -p
   git commit -m "feat(ingestion): add retry policy"
   ```
4. Push branch:
   ```bash
   git push -u origin feat/NGN-23-ingestion-retry
   ```
5. Open a Merge Request (MR) to `main`.

## Merge Request Expectations

Each MR should include:
- Clear summary of what changed and why.
- Linked issue/ticket (if available).
- Testing notes (what was run locally).
- Backward-compatibility notes for any behavior changes.

Keep MRs small. Large MRs slow down review and increase risk.

## Recommended GitLab Repository Rules

For a safer team workflow, configure:

1. Protect `main`:
- No direct pushes.
- Merge requests required.

2. Approval policy:
- At least 1 reviewer approval before merge.

3. Pipeline policy:
- Require successful pipeline before merge.

4. Merge strategy:
- Prefer squash merge for cleaner history.
- Enable auto-delete source branch after merge.

## Rebase and Conflict Handling

If your branch is behind `main`:

```bash
git fetch origin
git pull --rebase origin main
```

Resolve conflicts, then:

```bash
git add <resolved-files>
git rebase --continue
git push --force-with-lease
```

Use `--force-with-lease` (not `--force`) when updating a rebased branch.

## Quality Checks Before Opening MR

Run these locally where available:

```bash
uv run ruff check .
uv run ruff format .
uv run mypy src
uv run pytest
```

If a check is skipped, mention it in the MR description.
