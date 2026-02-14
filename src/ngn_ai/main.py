import asyncio
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator, Dict, List, Optional, cast
from uuid import UUID

import structlog
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from ngn_ai.di import get_container
from ngn_ai.infra.database import async_session_factory
from ngn_ai.infra.logging import configure_logging
from ngn_ai.infra.middleware import (
    AccessLogMiddleware,
    RequestIDMiddleware,
    global_exception_handler,
    limiter,
)
from ngn_ai.services.asr.worker import ASRWorker
from ngn_ai.services.diarization.worker import DiarizationWorker
from ngn_ai.services.ingestion.api.router import router as ingestion_router
from ngn_ai.services.nlp.worker import NLPWorker
from ngn_ai.services.orchestrator.adapters.postgres_repo import PostgresStateRepository
from ngn_ai.services.orchestrator.domain.models import JobState
from ngn_ai.services.orchestrator.ports.repository import StateRepository
from ngn_ai.services.orchestrator.worker import OrchestratorWorker
from ngn_ai.settings import settings

# Configure logging at startup
configure_logging()
logger = structlog.get_logger()

# Workers list to keep references
workers: List[asyncio.Task[Any]] = []


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info("app_startup")

    # Initialize container manually for workers to access the SHARED event bus
    # In a real app with separation, workers would be separate processes.
    # Here for MVP with InProcessEventBus, we must run them in the same generic loop
    # OR we use the container's singleton bus.

    # We access the app container (setup by Dishka)
    # But setup_dishka happens after app creation.
    # We can access app.state.dishka_container usually.

    container = app.state.dishka_container
    from ngn_ai.infra.event_bus import EventBus

    event_bus = await container.get(EventBus)

    # Start Workers (Monolith Mode)
    # We need to give them a way to get sessions.
    # Since they are not in a request, they can't use the Request scoped session from DI easily
    # without creating a scope.
    # For MVP, we'll instantiate them with the bus and let them manage their own DB if needed,
    # or pass the session factory.

    # Orchestrator needs repo. We'll pass a factory-like lambda or just the session factory to it?
    # Actually, let's just cheat slightly for MVP and instantiate the repo with,
    # a fresh session inside the worker
    # or inject the session factory.
    # I'll modify workers to accept a session_factory if they need DB.

    # But OrchestratorWorker needs StateRepository.
    # I'll wrap it.

    # Quick fix for OrchestratorWorker to access DB:
    class WorkerRepoFactory(StateRepository):  # type: ignore[misc]
        """Inline repo wrapper; StateRepository can resolve as Any in this context."""

        async def save(self, state: JobState) -> None:
            async with async_session_factory() as session:
                repo = PostgresStateRepository(session)
                await repo.save(state)
                await session.commit()

        async def get(self, job_id: UUID) -> Optional[JobState]:
            async with async_session_factory() as session:
                repo = PostgresStateRepository(session)
                return cast(Optional[JobState], await repo.get(job_id))

    orch_worker = OrchestratorWorker(event_bus, WorkerRepoFactory())
    asr_worker = ASRWorker(event_bus)
    diar_worker = DiarizationWorker(event_bus)
    nlp_worker = NLPWorker(event_bus)

    loop = asyncio.get_event_loop()
    workers.append(loop.create_task(orch_worker.start()))
    workers.append(loop.create_task(asr_worker.start()))
    workers.append(loop.create_task(diar_worker.start()))
    workers.append(loop.create_task(nlp_worker.start()))

    yield

    logger.info("app_shutdown")
    for w in workers:
        w.cancel()


def create_app() -> FastAPI:
    app = FastAPI(title="NGN Meeting Intelligence", version="0.1.0", lifespan=lifespan)

    # Middleware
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

    # Routes
    app.include_router(ingestion_router, prefix="/api/v1")

    @app.get("/health")
    async def health() -> Dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready")
    async def ready() -> Dict[str, str]:
        # verify db connection
        return {"status": "ready"}

    @app.get("/version")
    async def version() -> Dict[str, str]:
        return {"version": "0.1.0"}

    # DI
    container = get_container()
    setup_dishka(container, app)

    return app


app = create_app()


def run() -> None:
    import uvicorn

    uvicorn.run("ngn_ai.main:app", host="0.0.0.0", port=8000, reload=settings.is_dev)
