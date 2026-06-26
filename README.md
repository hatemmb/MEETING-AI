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

**Requirements:** Python 3.11+, uv, Docker (for local Redis)

```bash
# 1. Clone and install
git clone <repo>
cd meeting-ai
uv sync
uv run pre-commit install

# 2. Copy env and add your OpenRouter key
cp .env.example .env
# edit .env and set OPENROUTER_API_KEY

# 3. Start local services
task docker:up

# 4. Run the app
task dev
```

The API will be at http://localhost:8000. Docs at http://localhost:8000/docs.

## Creating a job

```bash
curl -X POST http://localhost:8000/api/v1/jobs \
  -H "Content-Type: application/json" \
  -d ''{
    "backend_job_id": "my-job-123",
    "tenant_id": "my-tenant",
    "audio_ref": {
      "presigned_url": "https://your-storage.com/audio.mp3"
    },
    "webhook_url": "https://your-server.com/webhook",
    "webhook_secret": "your-secret"
  }''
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
task test          # run all tests (35, no external calls needed)
task test:cov      # with coverage report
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
