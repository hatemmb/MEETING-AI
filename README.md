# NGN Meeting Intelligence — AI Service

Async pipeline that ingests meeting audio, transcribes it via OpenRouter (Qwen 3 ASR), runs speaker diarization, summarises the transcript with Claude (Anthropic), and delivers structured results to a caller-supplied webhook.

## Architecture Overview

```
POST /api/v1/jobs
    │
    ▼ Redis queue
IngestionWorker ──── validates job, creates state, forwards to ASR
    │
    ▼ Redis queue
ASRWorker ──────────── transcribes audio via OpenRouter (Qwen 3 ASR Flash)
    │
    ▼ Redis queue
DiarizationWorker ─── speaker separation [documented stub — see Known Limitations]
    │
    ▼ Redis queue
NLPWorker ──────────── extracts summary, key points, action items via Claude
    │
    ▼ Redis queue
OrchestratorWorker ─── sends job.completed webhook with full structured result
```

All five workers run within the same FastAPI process (monolith mode). See [ARCHITECTURE.md](ARCHITECTURE.md) for the full design rationale.

**Framework**: FastAPI + Uvicorn  
**Queues**: Redis (RPUSH / BLPOP)  
**Job state**: Redis (TTL-backed hash)  
**ASR**: OpenRouter — `qwen/qwen3-asr-flash-2026-02-10`  
**NLP**: Anthropic — `claude-sonnet-4-6`  
**Storage**: MinIO (S3-compatible) for audio files  
**Database**: PostgreSQL schemas reserved (Alembic migration; no tables in MVP)

---

## Prerequisites

- [uv](https://github.com/astral-sh/uv) — dependency management
- [Task](https://taskfile.dev/) — development task runner
- Docker Desktop — local infrastructure (Redis, MinIO, PostgreSQL)
- An **OpenRouter API key** — [openrouter.ai/keys](https://openrouter.ai/keys)
- An **Anthropic API key** — [console.anthropic.com](https://console.anthropic.com/)

### Installing Task

```bash
# macOS
brew install go-task

# Linux
sh -c "$(curl --location https://taskfile.dev/install.sh)" -- -d -b ~/.local/bin

# Windows (PowerShell)
choco install go-task
# or
scoop install task
```

---

## Setup & Running

### 1. Configure environment

```bash
cp .env.example .env
```

Edit `.env` and fill in **at minimum**:

```dotenv
OPENROUTER_API_KEY=sk-or-...       # required for ASR
ANTHROPIC_API_KEY=sk-ant-...       # required for NLP summarisation
SECRET_KEY=<random 32+ char string> # generate: python -c "import secrets; print(secrets.token_hex(32))"
```

All other values have sensible defaults for local development.

### 2. Start infrastructure

```bash
docker-compose up -d
```

Services started: PostgreSQL 16, Redis 7, MinIO.

### 3. Install dependencies & Git hooks

```bash
task install
```

> **Note**: This installs pre-commit hooks that run `ruff` on every commit. Commits are blocked on linting errors.

### 4. Run database migrations

```bash
uv run alembic upgrade head
```

### 5. Start the application

```bash
uv run app
```

API available at **http://localhost:8000/docs**

All five pipeline workers start automatically within the same process.

---

## API

### Submit a job

```http
POST /api/v1/jobs
Content-Type: application/json

{
  "backend_job_id": "550e8400-e29b-41d4-a716-446655440000",
  "tenant_id":      "6ba7b810-9dad-11d1-80b4-00c04fd430c8",
  "audio_ref": {
    "presigned_url": "https://your-storage.example.com/audio.mp3?..."
  },
  "webhook_url":    "https://your-server.example.com/webhooks/ngn",
  "webhook_secret": "your-hmac-signing-secret",
  "language_hint":  "en"
}
```

Returns `202 Accepted`:

```json
{ "ai_job_id": "...", "status": "QUEUED" }
```

### Webhook events delivered to your server

| Event type               | Triggered by          |
|--------------------------|-----------------------|
| `job.started`            | IngestionWorker       |
| `asr.started`            | ASRWorker             |
| `asr.completed`          | ASRWorker             |
| `diarization.started`    | DiarizationWorker     |
| `diarization.completed`  | DiarizationWorker     |
| `nlp.started`            | NLPWorker             |
| `job.completed`          | OrchestratorWorker    |
| `job.failed`             | Any worker on error   |

Every webhook is signed with `HMAC-SHA256`. Verify with:

```python
import hashlib, hmac, json

body = request.body()
expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
assert hmac.compare_digest(request.headers["X-Signature"], expected)
```

The `job.completed` payload includes the full result:

```json
{
  "event_type": "job.completed",
  "result": {
    "transcript": "Alice: Good morning...",
    "diarization": { "speakers": [...], "is_stub": true },
    "nlp": {
      "summary": "...",
      "key_points": ["...", "..."],
      "action_items": [{ "task": "...", "owner": "Alice", "due_date": null }],
      "sentiment": "positive"
    }
  }
}
```

---

## Running Tests

```bash
# All tests (no real Redis, OpenRouter, or Anthropic needed)
uv run pytest

# Unit tests only
uv run pytest tests/unit

# Integration tests only (end-to-end pipeline with mocked external APIs)
uv run pytest tests/integration

# E2E HTTP tests only
uv run pytest tests/e2e

# With coverage report
uv run pytest --cov=src/ngn_ai --cov-report=term-missing
```

---

## Linting & Type Checking

```bash
uv run ruff check .
uv run ruff format .
uv run mypy src
```

---

## Worker Entrypoints (standalone mode)

Workers can also run as separate processes (requires all services to share the same Redis):

```bash
uv run worker_asr
uv run worker_diarization
uv run worker_nlp
uv run worker_orchestrator
```

---

## Known Limitations

| Area               | Status        | Notes                                                                                   |
|--------------------|---------------|-----------------------------------------------------------------------------------------|
| **Diarization**    | Stub          | `StubDiarizer` passes transcript through as single speaker. Real implementation requires a specialised model (pyannote, AssemblyAI, etc.). See [ARCHITECTURE.md](ARCHITECTURE.md). |
| **Authentication** | Not implemented | No API key or JWT on the ingestion endpoint. Add before production.                    |
| **PostgreSQL**     | Reserved      | Schemas created by migration; job state uses Redis for MVP. Full audit trail is future work. |
| **Chunked audio**  | Not wired     | `chunk_manifest` is accepted and forwarded but not yet processed by the ASR adapter.   |
| **Rate limiting**  | Not active    | `slowapi` is imported but no limits are applied to endpoints yet.                      |

---

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — design decisions, chosen patterns, service status
- [docs/01-project-structure.md](docs/01-project-structure.md) — directory layout
- [docs/02-infrastructure-summary.md](docs/02-infrastructure-summary.md) — runtime components
- [docs/03-services-and-workflow.md](docs/03-services-and-workflow.md) — pipeline stages
- [docs/04-testing-and-quality.md](docs/04-testing-and-quality.md) — testing strategy
- [CONTRIBUTING.md](docs/CONTRIBUTING.md) — branching, commits, MR process
