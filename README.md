# Meeting AI Services

An async pipeline that takes a meeting audio file and gives you back a structured
summary, key points, and action items delivered via webhook.

Everything runs through Redis queues. Five workers handle the stages in sequence.
No database — Redis is the only persistence layer.

## What it does

```
POST /api/v1/jobs  (audio URL + webhook URL)
  |
  +--> Transcribe audio (OpenRouter Qwen3 ASR)
  +--> Speaker diarization (not implemented yet - see docs)
  +--> Summarize transcript (OpenRouter Gemini)
  +--> Send result to your webhook
```

## Tech stack

- **FastAPI** — HTTP API
- **Redis** — job state + inter-service queues
- **OpenRouter** — ASR (Qwen3) and summarization (Gemini)
- **fsspec** — saves transcript and summary files (local filesystem by default, S3/GCS/MinIO in production)
- **structlog** — JSON structured logs

## Setup

### 1. Install uv (Python package manager)

```bash
# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2. Install Task (command runner)

```bash
# Windows — pick one:
choco install go-task        # via Chocolatey
winget install Task.Task     # via winget

# macOS
brew install go-task

# Linux
sh -c "$(curl --location https://taskfile.dev/install.sh)" -- -d -b /usr/local/bin
```

### 3. Clone and install dependencies

```bash
git clone <repo>
cd meeting-ai

# creates .venv and installs all dependencies into it
uv sync

# install pre-commit hooks (optional but recommended)
uv run pre-commit install
```

### 4. Configure environment

```powershell
# Windows (PowerShell or CMD)
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

Open `.env` and set your OpenRouter key:

```env
OPENROUTER_API_KEY=your_key_here
```

Get a key at https://openrouter.ai/keys — free tier is enough to test.

### 5. Run with Docker (recommended — includes hot reload)

Requires Docker Desktop with Compose v2.22+.

```bash
docker compose -f docker-compose.yml -p meeting-ai up --watch
```

`--watch` syncs your code changes into the running container automatically.
The server restarts whenever you edit a `.py` file — no rebuild needed.
Only `pyproject.toml` or `uv.lock` changes trigger a full rebuild.

Once it starts, verify it's up:

```powershell
# Windows (PowerShell)
Invoke-RestMethod http://localhost:8000/health/live
# or: curl.exe http://localhost:8000/health/live
```

```bash
# macOS / Linux / Git Bash
curl http://localhost:8000/health/live
```

Expected: `{"status": "live", "service": "meeting-ai"}`

### 6. Or run locally without Docker

Start Redis separately (or use `docker compose up redis`), then:

```bash
task dev
```

---

The API will be at http://localhost:8000.
Interactive docs (Swagger UI) at http://localhost:8000/docs.

## Creating a job

The easiest way is the interactive Swagger UI at **http://localhost:8000/docs** — works in any browser, no terminal needed.

Or via the terminal:

```powershell
# Windows — PowerShell
# Note: use curl.exe (not curl, which is an Invoke-WebRequest alias in PowerShell)
curl.exe -X POST http://localhost:8000/api/v1/jobs `
  -H "Content-Type: application/json" `
  -d '{\"backend_job_id\":\"my-job-123\",\"tenant_id\":\"my-tenant\",\"audio_ref\":{\"presigned_url\":\"https://your-storage.com/audio.mp3\"},\"webhook_url\":\"https://your-server.com/webhook\",\"webhook_secret\":\"your-secret\"}'
```

```bash
# macOS / Linux / Git Bash
curl -X POST http://localhost:8000/api/v1/jobs \
  -H "Content-Type: application/json" \
  -d '{
    "backend_job_id": "my-job-123",
    "tenant_id": "my-tenant",
    "audio_ref": { "presigned_url": "https://your-storage.com/audio.mp3" },
    "webhook_url": "https://your-server.com/webhook",
    "webhook_secret": "your-secret"
  }'
```

You will get back a `202 Accepted` with an `ai_job_id`. When the pipeline finishes,
your webhook receives a `job.completed` event with the full results.

## Webhook events

| Event | When |
|-------|------|
| `job.started` | job accepted and queued |
| `asr.started` | transcription started |
| `asr.completed` | transcript ready |
| `diarization.started` | diarization stage started |
| `diarization.completed` | diarization done (stub for now) |
| `nlp.started` | summarization started |
| `job.completed` | everything done, results attached |
| `job.failed` | something went wrong |

## Testing

```bash
task test          # run all 35 tests (no external calls needed)
task test:cov      # with coverage report

# or directly, without Task:
uv run python -m pytest
```

## Known limitations

- **Diarization is not implemented** — the stage exists but just passes through.
  See [docs/04-diarization.md](docs/04-diarization.md) for why and how to fix it.
- **No authentication** — the API is open. Add your own auth middleware before exposing this.
- **Audio must be a reachable URL** — we do not accept file uploads, audio comes in as
  a presigned URL.
- **Large files** — OpenRouter has limits. Audio longer than ~30 minutes may fail.

## Docs

- [Project structure](docs/01-project-structure.md)
- [Pipeline explained](docs/02-pipeline-and-services.md)
- [Storage](docs/03-storage.md)
- [Diarization roadmap](docs/04-diarization.md)
- [Tooling (ruff, mypy, pre-commit)](docs/05-tooling.md)
