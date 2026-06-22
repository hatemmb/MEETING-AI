"""FastAPI application factory and lifespan manager.

All five pipeline workers run as asyncio background tasks within the same
process (monolith mode). Each stage reads from its Redis queue, does work,
and publishes to the next stage's queue.

Pipeline:
  POST /api/v1/jobs
      → ingestion:queue   (IngestionWorker)
      → asr:queue         (ASRWorker        — OpenRouter transcription)
      → diarization:queue (DiarizationWorker — stub, see ARCHITECTURE.md)
      → nlp:queue         (NLPWorker        — Anthropic summarisation)
      → orchestrator:queue (OrchestratorWorker — final webhook + state)
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Dict

import redis.asyncio as redis
import structlog
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from ngn_ai.infra.logging import configure_logging
from ngn_ai.infra.middleware import (
    AccessLogMiddleware,
    RequestIDMiddleware,
    global_exception_handler,
    limiter,
)
from ngn_ai.services.asr.adapters.openrouter_transcriber import OpenRouterTranscriber
from ngn_ai.services.asr.adapters.redis_queue import RedisASRQueue
from ngn_ai.services.asr.application.worker import ASRWorker
from ngn_ai.services.diarization.adapters.redis_queue import RedisDiarizationQueue
from ngn_ai.services.diarization.adapters.stub_diarizer import StubDiarizer
from ngn_ai.services.diarization.application.worker import DiarizationWorker
from ngn_ai.services.ingestion.adapters.http_webhook import HttpWebhookAdapter
from ngn_ai.services.ingestion.adapters.redis_job_state import RedisJobStateAdapter
from ngn_ai.services.ingestion.adapters.redis_queue import RedisQueueAdapter
from ngn_ai.services.ingestion.api.router import router as ingestion_router
from ngn_ai.services.ingestion.application.service import IngestionService
from ngn_ai.services.ingestion.application.worker import IngestionWorker
from ngn_ai.services.nlp.adapters.anthropic_summariser import AnthropicSummariser
from ngn_ai.services.nlp.adapters.redis_queue import RedisNLPQueue
from ngn_ai.services.nlp.application.worker import NLPWorker
from ngn_ai.services.orchestrator.adapters.redis_queue import RedisOrchestratorQueue
from ngn_ai.services.orchestrator.application.worker import OrchestratorWorker
from ngn_ai.settings import settings

configure_logging()
logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    settings.validate_production_secrets()

    logger.info(
        "app_startup",
        event_type="app.startup",
        service_name=settings.SERVICE_NAME,
        env=settings.ENV,
    )

    redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)

    # ── Shared adapters ──────────────────────────────────────────────────────
    job_state = RedisJobStateAdapter(redis_client, settings.JOB_TTL)
    webhook = HttpWebhookAdapter(
        timeout_seconds=settings.WEBHOOK_TIMEOUT,
        max_retries=settings.WEBHOOK_MAX_RETRIES,
    )

    # ── Per-stage queues ─────────────────────────────────────────────────────
    ingestion_queue = RedisQueueAdapter(redis_client, settings.INGESTION_QUEUE_KEY)
    asr_queue = RedisASRQueue(redis_client, settings.ASR_QUEUE_KEY)
    diarization_queue = RedisDiarizationQueue(redis_client, settings.DIARIZATION_QUEUE_KEY)
    nlp_queue = RedisNLPQueue(redis_client, settings.NLP_QUEUE_KEY)
    orchestrator_queue = RedisOrchestratorQueue(redis_client, settings.ORCHESTRATOR_QUEUE_KEY)

    # ── Downstream NLP publisher queue (RedisNLPQueue also implements publish) ─
    nlp_publisher = RedisNLPQueue(redis_client, settings.ORCHESTRATOR_QUEUE_KEY)

    # ── Ingestion service (request handler) ─────────────────────────────────
    app.state.ingestion_service = IngestionService(job_state, ingestion_queue)
    app.state.redis = redis_client

    # ── Workers ──────────────────────────────────────────────────────────────
    stop_event = asyncio.Event()
    app.state.worker_stop_event = stop_event

    workers = [
        IngestionWorker(
            queue=ingestion_queue,
            next_queue=asr_queue,
            job_state=job_state,
            callback=webhook,
            poll_timeout_seconds=settings.WORKER_POLL_TIMEOUT,
        ),
        ASRWorker(
            queue=asr_queue,
            next_queue=diarization_queue,
            transcriber=OpenRouterTranscriber(
                api_key=settings.OPENROUTER_API_KEY,
                model=settings.OPENROUTER_ASR_MODEL,
                base_url=settings.OPENROUTER_BASE_URL,
            ),
            job_state=job_state,
            callback=webhook,
            poll_timeout_seconds=settings.WORKER_POLL_TIMEOUT,
        ),
        DiarizationWorker(
            queue=diarization_queue,
            next_queue=nlp_queue,
            diarizer=StubDiarizer(),
            job_state=job_state,
            callback=webhook,
            poll_timeout_seconds=settings.WORKER_POLL_TIMEOUT,
        ),
        NLPWorker(
            queue=nlp_queue,
            next_queue=nlp_publisher,
            summariser=AnthropicSummariser(
                api_key=settings.ANTHROPIC_API_KEY,
                model=settings.ANTHROPIC_NLP_MODEL,
            ),
            job_state=job_state,
            callback=webhook,
            poll_timeout_seconds=settings.WORKER_POLL_TIMEOUT,
        ),
        OrchestratorWorker(
            queue=orchestrator_queue,
            job_state=job_state,
            callback=webhook,
            poll_timeout_seconds=settings.WORKER_POLL_TIMEOUT,
        ),
    ]

    worker_tasks = [asyncio.create_task(w.run(stop_event)) for w in workers]
    app.state.worker_tasks = worker_tasks

    logger.info(
        "all_workers_started",
        event_type="app.workers_ready",
        worker_count=len(worker_tasks),
    )

    yield

    # ── Graceful shutdown ────────────────────────────────────────────────────
    stop_event.set()
    shutdown_timeout = settings.WORKER_POLL_TIMEOUT + 2
    for task in worker_tasks:
        try:
            await asyncio.wait_for(task, timeout=shutdown_timeout)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            task.cancel()

    await redis_client.aclose()  # type: ignore[attr-defined]
    logger.info("app_shutdown", event_type="app.shutdown", service_name=settings.SERVICE_NAME)


def create_app() -> FastAPI:
    app = FastAPI(
        title="NGN Meeting Intelligence — AI Service",
        version="1.0.0",
        description=(
            "Async pipeline: audio ingestion → ASR (OpenRouter) "
            "→ diarization → NLP summarisation (Anthropic) → webhook delivery."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(AccessLogMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.limiter = limiter
    app.add_exception_handler(Exception, global_exception_handler)

    # Mount ingestion router at both the bare and versioned prefix so the
    # Swagger UI and the README example both work.
    app.include_router(ingestion_router)
    app.include_router(ingestion_router, prefix="/api/v1")

    @app.get("/health/live", tags=["health"])
    async def health_live() -> Dict[str, str]:
        return {"status": "live", "service": settings.SERVICE_NAME}

    @app.get("/health/ready", tags=["health"])
    async def health_ready(request: Request) -> Dict[str, str]:
        redis_client = getattr(request.app.state, "redis", None)
        if redis_client is None:
            raise HTTPException(status_code=503, detail="redis_unavailable")
        try:
            await redis_client.ping()
        except Exception as exc:
            logger.error("health_ready_failed", event_type="health.ready", error=str(exc))
            raise HTTPException(status_code=503, detail="redis_unavailable") from exc
        return {"status": "ready"}

    @app.get("/health", tags=["health"])
    async def health_compat() -> Dict[str, str]:
        return {"status": "live", "service": settings.SERVICE_NAME}

    @app.get("/version", tags=["meta"])
    async def version() -> Dict[str, str]:
        return {"version": "1.0.0"}

    return app


app = create_app()


def run() -> None:
    import uvicorn

    uvicorn.run("ngn_ai.main:app", host="0.0.0.0", port=8000, reload=settings.is_dev)
