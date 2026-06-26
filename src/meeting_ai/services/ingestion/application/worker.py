"""Ingestion worker — first stage of the processing pipeline.

Responsibilities:
- Consume job events from the ingestion queue.
- Transition job state QUEUED → STARTED.
- Send ``job.started`` webhook to the caller.
- Forward the enriched event to the ASR queue for the next stage.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import structlog

from meeting_ai.services.ingestion.domain.status import JobStatus
from meeting_ai.services.ingestion.ports.callback import CallbackPort
from meeting_ai.services.ingestion.ports.job_state import JobStatePort
from meeting_ai.services.ingestion.ports.queue import QueueConsumerPort, QueuePort

logger = structlog.get_logger()


class IngestionWorker:
    def __init__(
        self,
        queue: QueueConsumerPort,
        next_queue: QueuePort,
        job_state: JobStatePort,
        callback: CallbackPort,
        *,
        poll_timeout_seconds: int,
    ) -> None:
        self.queue = queue
        self.next_queue = next_queue
        self.job_state = job_state
        self.callback = callback
        self.poll_timeout_seconds = poll_timeout_seconds

    async def run(self, stop_event: asyncio.Event) -> None:
        logger.info("ingestion_worker_started", event_type="worker.started", stage="ingestion")

        while not stop_event.is_set():
            try:
                event = await self.queue.consume(timeout_seconds=self.poll_timeout_seconds)
                if event is None:
                    continue
                await self._process_event(event)
            except Exception as exc:
                logger.error(
                    "ingestion_worker_loop_error",
                    event_type="worker.error",
                    stage="ingestion",
                    error=str(exc),
                )
                await asyncio.sleep(1)

        logger.info("ingestion_worker_stopped", event_type="worker.stopped", stage="ingestion")

    async def _process_event(self, event: dict[str, Any]) -> None:
        ai_job_id = str(event["ai_job_id"])
        backend_job_id = str(event["backend_job_id"])
        tenant_id = str(event["tenant_id"])
        webhook_url = str(event["webhook_url"])
        webhook_secret = str(event["webhook_secret"])

        ctx = {
            "ai_job_id": ai_job_id,
            "backend_job_id": backend_job_id,
            "tenant_id": tenant_id,
            "stage": "ingestion",
        }

        try:
            await self.job_state.update_status(ai_job_id, JobStatus.STARTED)
            await self._send_webhook(
                webhook_url,
                webhook_secret,
                event_type="job.started",
                ai_job_id=ai_job_id,
                backend_job_id=backend_job_id,
                tenant_id=tenant_id,
                status=JobStatus.STARTED,
            )
            logger.info("job_started", event_type="job.started", **ctx)

            # Forward to ASR queue; the event envelope already carries audio_ref etc.
            await self.next_queue.publish(event)
            logger.info("job_forwarded_to_asr", event_type="ingestion.forwarded", **ctx)

        except Exception as exc:
            await self._mark_failed(ai_job_id, webhook_url, webhook_secret, exc, ctx)

    async def _mark_failed(
        self,
        ai_job_id: str,
        webhook_url: str,
        webhook_secret: str,
        exc: Exception,
        ctx: dict[str, Any],
    ) -> None:
        try:
            await self.job_state.update_status(ai_job_id, JobStatus.FAILED)
        except Exception as mark_exc:
            logger.error("mark_failed_error", error=str(mark_exc), **ctx)

        logger.error("job_failed", event_type="job.failed", error=str(exc), **ctx)

        try:
            await self._send_webhook(
                webhook_url,
                webhook_secret,
                event_type="job.failed",
                ai_job_id=ai_job_id,
                backend_job_id=ctx.get("backend_job_id", ""),
                tenant_id=ctx.get("tenant_id", ""),
                status=JobStatus.FAILED,
                reason=str(exc),
            )
        except Exception as wh_exc:
            logger.error("webhook_failed_error", error=str(wh_exc), **ctx)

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
        reason: str | None = None,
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
        if reason is not None:
            payload["reason"] = reason
        await self.callback.send_event(webhook_url, webhook_secret, payload)
