"""Orchestrator worker — final stage of the processing pipeline.

Consumes fully-processed events from the orchestrator queue (after NLP),
updates the job state to COMPLETED, and sends the final ``job.completed``
webhook with the full structured result payload.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import structlog

from meeting_ai.services.ingestion.adapters.http_webhook import HttpWebhookAdapter
from meeting_ai.services.ingestion.adapters.redis_job_state import RedisJobStateAdapter
from meeting_ai.services.ingestion.domain.status import JobStatus

from ..domain.models import CompletedJob
from ..ports.queue import OrchestratorQueueConsumerPort

logger = structlog.get_logger()


class OrchestratorWorker:
    def __init__(
        self,
        queue: OrchestratorQueueConsumerPort,
        job_state: RedisJobStateAdapter,
        callback: HttpWebhookAdapter,
        *,
        poll_timeout_seconds: int,
    ) -> None:
        self.queue = queue
        self.job_state = job_state
        self.callback = callback
        self.poll_timeout_seconds = poll_timeout_seconds

    async def run(self, stop_event: asyncio.Event) -> None:
        logger.info(
            "orchestrator_worker_started", event_type="worker.started", stage="orchestrator"
        )

        while not stop_event.is_set():
            try:
                event = await self.queue.consume(timeout_seconds=self.poll_timeout_seconds)
                if event is None:
                    continue
                await self._process_event(event)
            except Exception as exc:
                logger.error(
                    "orchestrator_worker_loop_error",
                    event_type="worker.error",
                    stage="orchestrator",
                    error=str(exc),
                )
                await asyncio.sleep(1)

        logger.info(
            "orchestrator_worker_stopped", event_type="worker.stopped", stage="orchestrator"
        )

    async def _process_event(self, event: dict[str, Any]) -> None:
        job = CompletedJob.from_event(event)
        ctx = {
            "ai_job_id": job.ai_job_id,
            "backend_job_id": job.backend_job_id,
            "tenant_id": job.tenant_id,
            "stage": "orchestrator",
        }

        try:
            await self.job_state.update_status(job.ai_job_id, JobStatus.COMPLETED)

            payload: dict[str, Any] = {
                "event_id": str(uuid4()),
                "event_type": "job.completed",
                "occurred_at": datetime.now(timezone.utc).isoformat(),
                "ai_job_id": job.ai_job_id,
                "backend_job_id": job.backend_job_id,
                "tenant_id": job.tenant_id,
                "status": JobStatus.COMPLETED.value,
                "result": {
                    "transcript": job.transcript,
                    "diarization": job.diarization,
                    "nlp": job.nlp_result,
                },
            }

            await self.callback.send_event(job.webhook_url, job.webhook_secret, payload)
            logger.info("job_completed", event_type="job.completed", **ctx)

        except Exception as exc:
            logger.error(
                "orchestrator_finalisation_error",
                event_type="orchestrator.error",
                error=str(exc),
                **ctx,
            )
            try:
                await self.job_state.update_status(job.ai_job_id, JobStatus.FAILED)
                await self.callback.send_event(
                    job.webhook_url,
                    job.webhook_secret,
                    {
                        "event_id": str(uuid4()),
                        "event_type": "job.failed",
                        "occurred_at": datetime.now(timezone.utc).isoformat(),
                        "ai_job_id": job.ai_job_id,
                        "backend_job_id": job.backend_job_id,
                        "tenant_id": job.tenant_id,
                        "status": JobStatus.FAILED.value,
                        "stage": "orchestrator",
                        "reason": str(exc),
                    },
                )
            except Exception as inner_exc:
                logger.error("orchestrator_cleanup_error", error=str(inner_exc), **ctx)


async def _run_standalone() -> None:
    import redis.asyncio as aioredis

    from meeting_ai.infra.logging import configure_logging
    from meeting_ai.settings import settings

    from ..adapters.redis_queue import RedisOrchestratorQueue

    configure_logging()
    r = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    queue = RedisOrchestratorQueue(r, settings.ORCHESTRATOR_QUEUE_KEY)
    job_state = RedisJobStateAdapter(r, settings.JOB_TTL)
    webhook = HttpWebhookAdapter(
        timeout_seconds=settings.WEBHOOK_TIMEOUT,
        max_retries=settings.WEBHOOK_MAX_RETRIES,
    )
    worker = OrchestratorWorker(
        queue=queue,
        job_state=job_state,
        callback=webhook,
        poll_timeout_seconds=settings.WORKER_POLL_TIMEOUT,
    )
    stop_event = asyncio.Event()
    await worker.run(stop_event)


def main() -> None:
    asyncio.run(_run_standalone())


if __name__ == "__main__":
    main()
