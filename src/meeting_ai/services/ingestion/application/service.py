from __future__ import annotations

from typing import Any
from uuid import uuid4

import structlog

from meeting_ai.services.ingestion.application.commands import CreateJobCommand
from meeting_ai.services.ingestion.domain.errors import QueuePublishError
from meeting_ai.services.ingestion.domain.job_state import JobState
from meeting_ai.services.ingestion.domain.status import JobStatus
from meeting_ai.services.ingestion.ports.job_state import JobStatePort
from meeting_ai.services.ingestion.ports.queue import QueuePort

logger = structlog.get_logger()


class IngestionService:
    def __init__(self, job_state: JobStatePort, queue: QueuePort):
        self.job_state = job_state
        self.queue = queue

    async def create_job(self, command: CreateJobCommand) -> JobState:
        ai_job_id = str(uuid4())
        requested_job = JobState.queued(
            ai_job_id=ai_job_id,
            backend_job_id=command.backend_job_id,
            tenant_id=command.tenant_id,
            audio_ref=command.audio_ref,
        )

        stored_job = await self.job_state.create(requested_job)

        context = {
            "ai_job_id": stored_job.ai_job_id,
            "backend_job_id": stored_job.backend_job_id,
            "tenant_id": stored_job.tenant_id,
        }

        if stored_job.ai_job_id != ai_job_id:
            logger.info("job_idempotency_hit", event_type="job.created", **context)
            return stored_job

        queue_event: dict[str, Any] = {
            "ai_job_id": stored_job.ai_job_id,
            "backend_job_id": stored_job.backend_job_id,
            "tenant_id": stored_job.tenant_id,
            "audio_ref": command.audio_ref,
            "language_hint": command.language_hint,
            "webhook_url": command.webhook_url,
            "webhook_secret": command.webhook_secret,
            "chunk_manifest": command.chunk_manifest,
        }

        try:
            await self.queue.publish(queue_event)
        except Exception as exc:
            try:
                await self.job_state.update_status(stored_job.ai_job_id, JobStatus.FAILED)
            except Exception as mark_failed_exc:
                logger.error(
                    "job_mark_failed_error",
                    event_type="job.failed",
                    error=str(mark_failed_exc),
                    **context,
                )
            logger.error(
                "job_enqueue_failed",
                event_type="job.failed",
                error=str(exc),
                **context,
            )
            raise QueuePublishError(stored_job.ai_job_id) from exc

        logger.info("job_created", event_type="job.created", **context)
        return stored_job
