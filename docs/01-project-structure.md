# Step 1: Project Structure

## Goal
Provide a quick map of where core concerns live in the repository.

## Top-Level Layout
- `src/ngn_ai`: Application source code.
- `tests`: Unit and end-to-end tests.
- `migrations`: Alembic migration configuration and versions.
- `docker-compose.yml`: Local stack (app, Postgres, Redis, MinIO).
- `Dockerfile`: Container image build for the app.
- `pyproject.toml`: Dependencies, scripts, and tooling config.

## Source Structure (`src/ngn_ai`)
- `main.py`: App entrypoint.
- `settings.py`: Configuration and environment settings.
- `di.py`: Dependency injection wiring.
- `contracts/`: Shared DTOs and event contracts.
- `infra/`: Cross-cutting infrastructure (DB, event bus, logging, middleware).
- `services/`: Bounded service modules.

## Service Module Pattern
Each service follows hexagonal-style boundaries where applicable:
- `domain`: Core models.
- `ports`: Interfaces.
- `adapters`: Implementations.
- `application`: Business use-cases.
- `api`: HTTP endpoints (for ingestion).
- `worker.py`: Background workflow handlers (for orchestrator/ASR/diarization/NLP).
