# Architecture

## Overview

Meeting AI Services is a 5-stage async pipeline. Each stage is a separate worker
that reads from its Redis queue, does some work, and puts the result into the next queue.

```
ingestion -> asr -> diarization -> nlp -> orchestrator
```

All workers run in the same process as asyncio tasks (monolith mode). They can also
be run as separate processes using the `worker_*` scripts in pyproject.toml.

## Why Redis queues instead of direct calls

We could have each worker call the next one directly. But Redis queues give us:

1. Workers are decoupled - if NLP is slow, ASR doesn''t block
2. Easy to scale - just run more instances of a slow worker
3. Events survive restarts - job doesn''t get lost if something crashes
4. Job state is naturally stored in Redis alongside the queues

## Service structure (hexagonal architecture)

Each service has the same folder layout:

```
domain/      models and errors, no external dependencies
ports/       abstract interfaces (ABCs)
adapters/    concrete implementations that talk to Redis, HTTP, etc.
application/ worker that orchestrates the above
```

The domain does not import from adapters. The adapters implement the ports.
This makes it easy to test the domain logic without real Redis or real APIs.

## Pipeline stages

| Stage | Queue | What it does |
|-------|-------|-------------|
| Ingestion | `ingestion:queue:jobs` | validates request, creates job, sends to ASR |
| ASR | `asr:queue:jobs` | downloads audio, calls OpenRouter Qwen3, gets transcript |
| Diarization | `diarization:queue:jobs` | **not implemented** - passes through |
| NLP | `nlp:queue:jobs` | sends transcript to Gemini, extracts summary + action items |
| Orchestrator | `orchestrator:queue:jobs` | marks job COMPLETED, sends final webhook |

## Storage

We use [fsspec](https://filesystem-spec.readthedocs.io/) for output storage, which means one config
line switches between local files and cloud storage:

```env
STORAGE_URL=file:///tmp/meeting-ai     # local dev — no setup needed
STORAGE_URL=s3://my-bucket/meeting-ai  # S3, MinIO, Cloudflare R2, etc.
```

Two files are written per job:
- `transcripts/{job_id}/transcript.txt` — raw ASR output
- `summaries/{job_id}/summary.json` — structured NLP output

Audio input is not stored — it comes in as a presigned URL and gets downloaded
directly by the ASR worker. See [docs/03-storage.md](docs/03-storage.md) for setup details.

## Known limitations

### Diarization is not done

Speaker diarization (who said what) requires a real model or API.
For now the stage just passes events through with `is_stub: true`.
See [docs/04-diarization.md](docs/04-diarization.md).

### No auth

The HTTP API has no authentication. This is intentional for an MVP.

### Audio size

OpenRouter has file size limits for ASR. Very long recordings may fail.

### Job state TTL

Jobs are stored in Redis with a 24-hour TTL (`JOB_TTL` env var). After that
the state is gone. A production system would want durable storage for this.
