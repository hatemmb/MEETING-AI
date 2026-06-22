# Architecture Decision Record — NGN Meeting Intelligence AI Service

## Chosen Patterns

### Event Mechanism: Redis-based Choreography

**Decision**: Inter-service communication uses Redis lists (`RPUSH` / `BLPOP`).  
**Rejected alternative**: In-process event bus (the `InProcessEventBus` previously in `infra/event_bus.py` has been deleted).

**Rationale**:
- Redis queues are already required for job state; no additional dependency.
- Each stage is independently testable by publishing to / consuming from a queue.
- Can be swapped for Kafka/Redpanda with no changes to domain or port code — only the adapter (`adapters/redis_queue.py`) changes.

**Pattern**: Choreography (not orchestration).  
Each stage does its work and publishes to the next stage's queue. No central coordinator issues commands.

```
POST /api/v1/jobs
  → ingestion:queue:jobs   (IngestionWorker)
  → asr:queue:jobs         (ASRWorker        — OpenRouter ASR)
  → diarization:queue:jobs (DiarizationWorker — stub, see below)
  → nlp:queue:jobs         (NLPWorker        — Anthropic NLP)
  → orchestrator:queue:jobs (OrchestratorWorker — final webhook)
```

The pipeline event **envelope** is a plain `dict` that every stage reads from and enriches:

| Field         | Set by        | Description                              |
|---------------|---------------|------------------------------------------|
| ai_job_id     | Ingestion     | NGN's internal job UUID                  |
| backend_job_id | Ingestion    | Caller's own job reference               |
| tenant_id     | Ingestion     | Tenant isolation                         |
| webhook_url   | Ingestion     | Callback URL for lifecycle events        |
| webhook_secret | Ingestion    | HMAC-SHA256 signing secret               |
| audio_ref     | Ingestion     | `{presigned_url}` or `{bucket, key}`     |
| language_hint | Ingestion     | Optional BCP-47 language tag             |
| transcript    | ASRWorker     | Raw transcript from OpenRouter           |
| diarization   | DiarizationWorker | Speaker segments (stub in MVP)       |
| nlp_result    | NLPWorker     | `{summary, key_points, action_items, sentiment}` |

### Persistence: Redis for MVP Job State

**Decision**: All transient job state is stored in Redis hashes with a 24-hour TTL.  
**PostgreSQL schemas** (`ingestion`, `orchestrator`) exist in the Alembic migration but hold no tables in the MVP. They are reserved for a future relational audit trail.

**Rationale**: Redis is already required for queuing. A second database for this MVP would add operational complexity with no functional benefit.

### Hexagonal Architecture (Ports & Adapters) per Service

Each service (`ingestion`, `asr`, `diarization`, `nlp`, `orchestrator`) is structured:

```
services/<name>/
├── domain/        # Pure business logic — no I/O, no framework imports
│   ├── models.py  # Dataclasses / domain entities
│   └── errors.py  # Domain-specific exceptions
├── ports/         # Abstract interfaces (ABCs)
│   ├── queue.py   # Producer / consumer port
│   └── ...        # Service-specific ports (transcriber, summariser, etc.)
├── adapters/      # Concrete implementations of ports
│   ├── redis_queue.py   # Redis RPUSH/BLPOP
│   └── ...        # External API clients
└── application/
    └── worker.py  # Asyncio worker loop + standalone entrypoint
```

The `ingestion` service additionally has `api/` (HTTP router, Pydantic schemas).

---

## Service Implementation Status

| Service       | Status      | Notes                                                         |
|---------------|-------------|---------------------------------------------------------------|
| Ingestion     | ✅ Complete  | HTTP API, job creation, idempotency, SSRF protection          |
| ASR           | ✅ Complete  | Real OpenRouter call (`qwen/qwen3-asr-flash-2026-02-10`)     |
| Diarization   | ⚠️ Stub     | See "Known Limitations" below                                 |
| NLP           | ✅ Complete  | Real Anthropic call (`claude-sonnet-4-6`)                    |
| Orchestrator  | ✅ Complete  | Final state update + `job.completed` webhook with full result |

---

## Known Limitations

### Diarization — Documented Stub

**Status**: Not implemented.  
**Location**: `services/diarization/adapters/stub_diarizer.py`

The `StubDiarizer` adapter is a **transparent pass-through** that:
- Logs a `WARNING` clearly stating no real speaker separation was performed.
- Returns a single-speaker result with `is_stub: true` in the payload.
- Propagates this flag through the envelope so the NLP stage and the final webhook can distinguish real from stub diarization.

**Why not implemented**: Real speaker diarization requires a specialised model — e.g.  
`pyannote/speaker-diarization-3.1` (requires HuggingFace licence + GPU inference) or  
a hosted provider such as AssemblyAI or AWS Transcribe diarization.  
Integrating a real model is a clear next step but out of scope for the MVP.

**Roadmap**:
1. Choose a hosted diarization API (AssemblyAI is the fastest path).
2. Implement `AssemblyAIDiarizer(DiarizerPort)` in `adapters/`.
3. Replace `StubDiarizer()` in `main.py` — no other code changes required.

### Audio Source for ASR

The `OpenRouterTranscriber` downloads audio from either a presigned S3/MinIO URL or fetches it directly from MinIO (bucket + key). In the MVP, the caller must provide an accessible audio URL. Chunked manifest support is not yet wired into the ASR adapter.

### In-process Workers (Monolith Mode)

All five workers run as `asyncio.create_task` coroutines within the single FastAPI process. The standalone `uv run worker_asr` etc. entrypoints exist for future horizontal scaling but share the same Redis queue infrastructure.

---

## Webhook Security

All webhooks are signed with `HMAC-SHA256` using the caller-provided `webhook_secret`. The `X-Signature` header lets receivers verify authenticity without TLS pinning. Inbound webhook URLs are validated against an SSRF allowlist (no `localhost`, RFC-1918 ranges, link-local, or multicast addresses).

---

## Future Work

1. **Real diarization** — see above.
2. **PostgreSQL persistence** — audit trail, historical job lookup beyond Redis TTL.
3. **Kafka/Redpanda** — swap `RedisXxxQueue` adapters; no domain changes needed.
4. **Authentication** — API key or JWT on the ingestion endpoint.
5. **Prometheus metrics** — instrument each queue transition.
6. **Chunked audio support** — process `chunk_manifest` in the ASR adapter.
