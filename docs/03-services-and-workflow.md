# Services and Workflow

## Pipeline Stages

```
HTTP Client
    │
    ▼  POST /api/v1/jobs  (202 Accepted)
┌─────────────────────────────────────────────┐
│  Ingestion Service (FastAPI + Redis)        │
│  - Validates request (UUID, SSRF check)     │
│  - Creates job in Redis state store         │
│  - Publishes event to ingestion:queue:jobs  │
└───────────────────┬─────────────────────────┘
                    │  [ingestion:queue:jobs]
                    ▼
┌─────────────────────────────────────────────┐
│  IngestionWorker                            │
│  - Updates state → STARTED                  │
│  - Webhook: job.started                     │
│  - Forwards event to asr:queue:jobs         │
└───────────────────┬─────────────────────────┘
                    │  [asr:queue:jobs]
                    ▼
┌─────────────────────────────────────────────┐
│  ASRWorker (OpenRouter)                     │
│  - Updates state → ASR_STARTED              │
│  - Webhook: asr.started                     │
│  - Fetches audio (presigned URL or MinIO)   │
│  - Calls OpenRouter: qwen/qwen3-asr-flash   │
│  - Updates state → ASR_COMPLETED            │
│  - Webhook: asr.completed                   │
│  - Enriches envelope with transcript        │
│  - Forwards to diarization:queue:jobs       │
└───────────────────┬─────────────────────────┘
                    │  [diarization:queue:jobs]
                    ▼
┌─────────────────────────────────────────────┐
│  DiarizationWorker  [⚠️ STUB — see below]   │
│  - Updates state → DIARIZATION_STARTED      │
│  - Webhook: diarization.started             │
│  - Runs StubDiarizer (single-speaker pass)  │
│  - Updates state → DIARIZATION_COMPLETED    │
│  - Webhook: diarization.completed           │
│  - Enriches envelope with diarization dict  │
│  - Forwards to nlp:queue:jobs               │
└───────────────────┬─────────────────────────┘
                    │  [nlp:queue:jobs]
                    ▼
┌─────────────────────────────────────────────┐
│  NLPWorker (Anthropic claude-sonnet-4-6)    │
│  - Updates state → NLP_STARTED              │
│  - Webhook: nlp.started                     │
│  - Calls Anthropic API with transcript      │
│  - Parses structured JSON response          │
│  - Enriches envelope with nlp_result        │
│  - Forwards to orchestrator:queue:jobs      │
└───────────────────┬─────────────────────────┘
                    │  [orchestrator:queue:jobs]
                    ▼
┌─────────────────────────────────────────────┐
│  OrchestratorWorker                         │
│  - Updates state → COMPLETED                │
│  - Webhook: job.completed  (full payload)   │
└─────────────────────────────────────────────┘
```

## Job Status Lifecycle

```
QUEUED → STARTED → ASR_STARTED → ASR_COMPLETED
       → DIARIZATION_STARTED → DIARIZATION_COMPLETED
       → NLP_STARTED → COMPLETED

Any stage → FAILED (on exception)
```

## Inter-service Communication

All stages communicate via **Redis RPUSH / BLPOP** (choreography pattern). The pipeline event envelope is a JSON-serialised dict that each stage enriches before publishing to the next queue. See [ARCHITECTURE.md](../ARCHITECTURE.md) for the full field specification and design rationale.

## Diarization — Documented Stub

Speaker diarization (`DiarizationWorker`) is a **transparent stub** in this MVP. The `StubDiarizer` adapter:

- Logs a `WARNING` on every invocation stating no real processing was performed.
- Returns a single-speaker block wrapping the ASR transcript verbatim.
- Sets `is_stub: true` in the diarization envelope field.

This is not silently faked — every webhook and log entry clearly indicates stub mode. See [ARCHITECTURE.md](../ARCHITECTURE.md#known-limitations) for the roadmap.

## Error Handling

Each worker catches exceptions at two levels:

1. **Processing level** (`_process_event`): domain errors and unexpected exceptions both update the job state to `FAILED` and attempt a `job.failed` webhook delivery.
2. **Loop level** (`run`): unexpected loop errors log and back off 1 second before retrying, ensuring a transient error in one event does not kill the worker.
