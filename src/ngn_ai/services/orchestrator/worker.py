import asyncio
from typing import Optional, cast
from uuid import UUID

import structlog
from ngn_ai.contracts.events import (
    DiarizationCompletedEvent,
    JobCreatedEvent,
    JobStartedEvent,
    NLPCompletedEvent,
    TranscriptionCompletedEvent,
)
from ngn_ai.infra.event_bus import EventBus

from .domain.models import JobState
from .ports.repository import StateRepository

logger = structlog.get_logger()


class OrchestratorWorker:
    def __init__(self, event_bus: EventBus, repo: StateRepository):
        self.event_bus = event_bus
        self.repo = repo

    async def start(self) -> None:
        logger.info("orchestrator_worker_started")
        # Subscribe to all relevant events
        self.event_bus.subscribe(JobCreatedEvent, self.handle_job_created)
        self.event_bus.subscribe(TranscriptionCompletedEvent, self.handle_transcription_completed)
        self.event_bus.subscribe(DiarizationCompletedEvent, self.handle_diarization_completed)
        self.event_bus.subscribe(NLPCompletedEvent, self.handle_nlp_completed)

        # Keep running
        while True:
            await asyncio.sleep(1)

    async def handle_job_created(self, event: JobCreatedEvent) -> None:
        logger.info("orchestrator_received_job_created", job_id=str(event.job_id))

        state = JobState(job_id=event.job_id, status="PENDING", current_step="INIT")
        await self.repo.save(state)

        # Trigger next step: ASR
        # In a real system, we might validate file first.
        # Here we just emit JobStarted
        await self.event_bus.publish(JobStartedEvent(job_id=event.job_id))

        # Then potentially trigger ASR via command or event?
        # The Architect implies Event-Driven.
        # So ASR Service should listen to JobStartedEvent? Or JobCreatedEvent?
        # "ASR (worker stub...)"
        # Let's say ASR starts on JobStartedEvent

    async def handle_transcription_completed(self, event: TranscriptionCompletedEvent) -> None:
        logger.info("orchestrator_transcription_done", job_id=str(event.job_id))
        state = await self.repo.get(event.job_id)
        if state:
            state.status = "TRANSCRIBING_DONE"
            state.current_step = "ASR_COMPLETED"
            await self.repo.save(state)

        # Verify next step triggers?
        # Actually Diarization service should listen to TranscriptionCompletedEvent directly?
        # Or Orchestrator emits "StartDiarization"?
        # "Event-Driven orchestration" usually means distinct events.
        # If Services listen to each other's completion events, it's Choreography.
        # If Orchestrator listens to completion and emits Command, it's Orchestration.
        # "Orchestrator (job state machine + emits events)"
        # Let's stick to Choreography for simplicity where logical (e.g. pipeline),
        # BUT Orchestrator tracks state.
        # Actually, if I strictly follow "Orchestrator emits events",
        # maybe Orchestrator listens to TranscriptionCompletedEvent
        # and emits StartDiarization?
        # But for MVP, let's keep it simple:
        # Workers listen to completion events of previous step.
        pass

    async def handle_diarization_completed(self, event: DiarizationCompletedEvent) -> None:
        logger.info("orchestrator_diarization_done", job_id=str(event.job_id))
        state = await self.repo.get(event.job_id)
        if state:
            state.status = "DIARIZING_DONE"
            state.current_step = "DIARIZATION_COMPLETED"
            await self.repo.save(state)

    async def handle_nlp_completed(self, event: NLPCompletedEvent) -> None:
        logger.info("orchestrator_nlp_done", job_id=str(event.job_id))
        state = await self.repo.get(event.job_id)
        if state:
            state.status = "COMPLETED"
            state.current_step = "FINISHED"
            await self.repo.save(state)


async def run() -> None:
    # Standalone entrypoint (placeholder for microservice deployment)
    # in real deployment, this would use Kafka/Redis bus and real DB connection usage
    from ngn_ai.infra.database import async_session_factory
    from ngn_ai.infra.event_bus import InProcessEventBus
    from ngn_ai.services.orchestrator.adapters.postgres_repo import (
        PostgresStateRepository,
    )

    logger.info("orchestrator_standalone_starting")
    bus = InProcessEventBus()

    # Factory for Repo
    class WorkerRepoFactory(StateRepository):
        async def save(self, state: JobState) -> None:
            async with async_session_factory() as session:
                repo = PostgresStateRepository(session)
                await repo.save(state)
                await session.commit()

        async def get(self, job_id: UUID) -> Optional[JobState]:
            async with async_session_factory() as session:
                repo = PostgresStateRepository(session)
                result = await repo.get(job_id)
                return cast(Optional[JobState], result)

    worker = OrchestratorWorker(bus, WorkerRepoFactory())
    await worker.start()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
