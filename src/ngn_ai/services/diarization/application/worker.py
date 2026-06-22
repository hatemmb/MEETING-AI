"""Diarization worker — third stage of the processing pipeline.

NOTE: Speaker diarization is a documented stub in this MVP.
      The StubDiarizer passes the transcript through as a single-speaker result
      and logs a warning. See ARCHITECTURE.md § Known Limitations.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import structlog

from ngn_ai.services.ingestion.adapters.http_webhook import HttpWebhookAdapter
from ngn_ai.services.ingestion.adapters.redis_job_state import RedisJobStateAdapter
from ngn_ai.services.ingestion.domain.status import JobStatus

from ..domain.errors import DiarizationError
from ..domain.models import DiarizationTask
from ..ports.diarizer import DiarizerPort
from ..ports.queue import (
    DiarizationQueueConsumerPort,
    DiarizationQueuePublisherPort,
)

logger = structlog.get_logger()


class DiarizationWorker:
    def __init__(
        self,
        queue: DiarizationQueueConsumerPort,
        next_queue: DiarizationQueuePublisherPort,
        diarizer: DiarizerPort,
        job_state: RedisJobStateAdapter,
        callback: HttpWebhookAdapter,
        *,
        poll_timeout_seconds: int,
    ) -> None:
        self.queue = queue
        self.next_queue = next_queue
        self.diarizer = diarizer
        self.job_state = job_state
        self.callback = callback
        self.poll_timeout_seconds = poll_timeout_seconds

    async def run(self, stop_event: asyncio.Event) -> None:
        logger.info("diarization_worker_started", event_type="worker.started", stage="diarization")

        while not stop_event.is_set():
            try:
                event = await self.queue.consume(timeout_seconds=self.poll_timeout_seconds)
                if event is None:
                    continue
                await self._process_event(event)
            except Exception as exc:
                logger.error(
                    "diarization_worker_loop_error",
                    event_type="worker.error",
                    stage="diarization",
                    error=str(exc),
                )
                await asyncio.sleep(1)

        logger.info("diarization_worker_stopped", event_type="worker.stopped", stage="diarization")

    async def _process_event(self, event: dict[str, Any]) -> None:
        ai_job_id = str(event["ai_job_id"])
        backend_job_id = str(event["backend_job_id"])
        tenant_id = str(event["tenant_id"])
        webhook_url = str(event["webhook_url"])
        webhook_secret = str(event["webhook_secret"])
        transcript = str(event.get("transcript", ""))

        ctx = {
            "ai_job_id": ai_job_id,
            "backend_job_id": backend_job_id,
            "tenant_id": tenant_id,
            "stage": "diarization",
        }

        try:
            await self.job_state.update_status(ai_job_id, JobStatus.DIARIZATION_STARTED)
            await self._send_webhook(
                webhook_url,
                webhook_secret,
                event_type="diarization.started",
                ai_job_id=ai_job_id,
                backend_job_id=backend_job_id,
                tenant_id=tenant_id,
                status=JobStatus.DIARIZATION_STARTED,
            )
            logger.info("diarization_started", event_type="diarization.started", **ctx)

            task = DiarizationTask(ai_job_id=ai_job_id, transcript=transcript)
            result = await self.diarizer.diarize(task)

            await self.job_state.update_status(ai_job_id, JobStatus.DIARIZATION_COMPLETED)
            extra: dict[str, Any] = {"is_stub": result.is_stub}
            await self._send_webhook(
                webhook_url,
                webhook_secret,
                event_type="diarization.completed",
                ai_job_id=ai_job_id,
                backend_job_id=backend_job_id,
                tenant_id=tenant_id,
                status=JobStatus.DIARIZATION_COMPLETED,
                extra=extra,
            )
            logger.info(
                "diarization_completed",
                event_type="diarization.completed",
                is_stub=result.is_stub,
                speaker_count=len(result.speakers),
                **ctx,
            )

            enriched = {**event, "diarization": result.to_dict()}
            await self.next_queue.publish(enriched)

        except DiarizationError as exc:
            await self._mark_failed(ai_job_id, webhook_url, webhook_secret, exc.reason, ctx)
        except Exception as exc:
            await self._mark_failed(ai_job_id, webhook_url, webhook_secret, str(exc), ctx)

    async def _mark_failed(
        self,
        ai_job_id: str,
        webhook_url: str,
        webhook_secret: str,
        reason: str,
        ctx: dict[str, Any],
    ) -> None:
        try:
            await self.job_state.update_status(ai_job_id, JobStatus.FAILED)
        except Exception as exc:
            logger.error("diarization_mark_failed_error", error=str(exc), **ctx)

        logger.error("diarization_failed", event_type="diarization.failed", reason=reason, **ctx)

        try:
            await self._send_webhook(
                webhook_url,
                webhook_secret,
                event_type="job.failed",
                ai_job_id=ai_job_id,
                backend_job_id=ctx.get("backend_job_id", ""),
                tenant_id=ctx.get("tenant_id", ""),
                status=JobStatus.FAILED,
                extra={"stage": "diarization", "reason": reason},
            )
        except Exception as exc:
            logger.error("diarization_failed_webhook_error", error=str(exc), **ctx)

    async def _send_webhook(
        self,
        webhook_url: str,
        webhook_secret: str,
        *,
        event_type: str,
        ai_job_id: str,
        backend_job_id: str,
        tenant_id: str,
        status: JobStatus,
        extra: dict[str, Any] | None = None,
    ) -> None:
        payload: dict[str, Any] = {
            "event_id": str(uuid4()),
            "event_type": event_type,
            "occurred_at": datetime.now(timezone.utc).isoformat(),
            "ai_job_id": ai_job_id,
            "backend_job_id": backend_job_id,
            "tenant_id": tenant_id,
            "status": status.value,
        }
        if extra:
            payload.update(extra)
        await self.callback.send_event(webhook_url, webhook_secret, payload)


async def _run_standalone() -> None:
    import redis.asyncio as aioredis

    from ngn_ai.infra.logging import configure_logging
    from ngn_ai.settings import settings

    from ..adapters.redis_queue import RedisDiarizationQueue
    from ..adapters.stub_diarizer import StubDiarizer

    configure_logging()
    r = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    queue = RedisDiarizationQueue(r, settings.DIARIZATION_QUEUE_KEY)
    next_queue = RedisDiarizationQueue(r, settings.NLP_QUEUE_KEY)
    job_state = RedisJobStateAdapter(r, settings.JOB_TTL)
    webhook = HttpWebhookAdapter(
        timeout_seconds=settings.WEBHOOK_TIMEOUT,
        max_retries=settings.WEBHOOK_MAX_RETRIES,
    )
    worker = DiarizationWorker(
        queue=queue,
        next_queue=next_queue,
        diarizer=StubDiarizer(),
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
