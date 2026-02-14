# NGN Meeting Intelligence – AI Service MVP

This repository contains the MVP for the NGN Meeting Intelligence AI Service, built as a modular monolith with strict service boundaries (hexagonal architecture) and event-driven orchestration.

## Architecture

- **Framework**: FastAPI + Uvicorn
- **Database**: PostgreSQL (Single instance, separate schemas per service) with AsyncPG & SQLAlchemy 2.0
- **Object Storage**: MinIO (S3-compatible)
- **Messaging**: In-Process Event Bus (designed to be swapped for Kafka/Redpanda)
- **Dependency Injection**: Dishka
- **migrations**: Alembic

### Services
- **Ingestion**: Handles job creation and file upload.
- **Orchestrator**: Manages job state and workflow coordination.
- **ASR**: Transcription worker stub.
- **Diarization**: Speaker separation worker stub.
- **NLP**: Summary and action item extraction stub.
- **Storage**: Metadata and object storage abstraction.

## Prerequisites

- [uv](https://github.com/astral-sh/uv) (for dependency management)
- [Task](https://taskfile.dev/) (for running development tasks)
- Docker Desktop (for local infrastructure)

### Installing Task

**Windows (PowerShell):**
```powershell
choco install go-task
# or
scoop install task
```

**macOS:**
```bash
brew install go-task
```

**Linux:**
```bash
sh -c "$(curl --location https://taskfile.dev/install.sh)" -- -d -b ~/.local/bin
```

## Setup & Running

1. **Start Infrastructure**:
   ```powershell
   docker-compose up -d
   ```

2. **Install Dependencies & Setup Git Hooks**:
   ```powershell
   task install
   ```
   
   **⚠️ IMPORTANT**: This installs pre-commit Git hooks that automatically run `ruff` checks before every commit. Commits will be blocked if there are linting errors.

3. **Run Migrations**:
   ```powershell
   uv run alembic upgrade head
   ```

4. **Start the Application**:
   ```powershell
   uv run app
   ```
   The API will be available at `http://localhost:8000/docs`.

   Note: In this MVP configuration, background workers (Orchestrator, ASR, etc.) are started automatically within the main application process.

## running Tests

Run all tests:
```powershell
uv run pytest
```

Run specific test suites:
```powershell
# Unit tests
uv run pytest tests/unit

# Integration tests (requires running docker-compose)
uv run pytest tests/integration

# E2E tests (requires running app)
uv run pytest tests/e2e
```

## Linting & Formatting

```powershell
uv run ruff check .
uv run ruff format .
uv run mypy src
```

## Worker Entrypoints

You can also run workers independently (though they require an external event bus adapter, currently configured for in-process memory sharing in monolith mode):

```powershell
uv run worker_orchestrator
uv run worker_asr
uv run worker_diarization
uv run worker_nlp
```

## Documentation

- Step-by-step docs index: `docs/README.md`
- Project structure: `docs/01-project-structure.md`
- Infrastructure summary: `docs/02-infrastructure-summary.md`
- Services/workflow: `docs/03-services-and-workflow.md`
- Testing/quality: `docs/04-testing-and-quality.md`
- Full implementation summary: `docs/implementation-summary.md`
