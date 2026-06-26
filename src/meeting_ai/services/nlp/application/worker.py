"""NLP worker — fourth stage of the processing pipeline.

Consumes events from the NLP queue, calls OpenRouter (Gemini) to produce
a structured meeting summary, and publishes the enriched event to the
orchestrator queue.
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
from meeting_ai.services.storage.ports import StoragePort

from ..domain.errors import NLPError
from ..domain.models import NLPTask
from ..ports.queue import NLPQueueConsumerPort, NLPQueuePublisherPort
from ..ports.summariser import SummariserPort

logger = structlog.get_logger()


class NLPWorker:
    def __init__(
        self,
        queue: NLPQueueConsumerPort,
        next_queue: NLPQueuePublisherPort,
        summariser: SummariserPort,
        job_state: RedisJobStateAdapter,
        callback: HttpWebhookAdapter,
        storage: StoragePort,
        *,
        poll_timeout_seconds: int,
    ) -> None:
        self.queue = queue
        self.next_queue = next_queue
        self.summariser = summariser
        self.job_state = job_state
        self.callback = callback
        self.storage = storage
        self.poll_timeout_seconds = poll_timeout_seconds

    async def run(self, stop_event: asyncio.Event) -> None:
        logger.info("nlp_worker_started", event_type="worker.started", stage="nlp")

        while not stop_event.is_set():
            try:
                event = await self.queue.consume(timeout_seconds=self.poll_timeout_seconds)
                if event is None:
                    continue
                await self._process_event(event)
            except Exception as exc:
                logger.error(
                    "nlp_worker_loop_error",
                    event_type="worker.error",
                    stage="nlp",
                    error=str(exc),
                )
                await asyncio.sleep(1)

        logger.info("nlp_worker_stopped", event_type="worker.stopped", stage="nlp")

    async def _process_event(self, event: dict[str, Any]) -> None:
        ai_job_id = str(event["ai_job_id"])
        backend_job_id = str(event["backend_job_id"])
        tenant_id = str(event["tenant_id"])
        webhook_url = str(event["webhook_url"])
        webhook_secret = str(event["webhook_secret"])
        transcript = str(event.get("transcript", ""))
        diarization: dict[str, Any] | None = event.get("diarization")

        ctx = {
            "ai_job_id": ai_job_id,
            "backend_job_id": backend_job_id,
            "tenant_id": tenant_id,
            "stage": "nlp",
        }

        try:
            await self.job_state.update_status(ai_job_id, JobStatus.NLP_STARTED)
            await self._send_webhook(
                webhook_url,
                webhook_secret,
                event_type="nlp.started",
                ai_job_id=ai_job_id,
                backend_job_id=backend_job_id,
                tenant_id=tenant_id,
                status=JobStatus.NLP_STARTED,
            )
            logger.info("nlp_started", event_type="nlp.started", **ctx)

            task = NLPTask(
                ai_job_id=ai_job_id,
                transcript=transcript,
                diarization=diarization,
            )
            result = await self.summariser.summarise(task)
            await self.storage.save_summary(ai_job_id, result.to_dict())

            enriched = {**event, "nlp_result": result.to_dict()}
            await self.next_queue.publish(enriched)

            logger.info(
                "nlp_completed",
                event_type="nlp.completed",
                key_points_count=len(result.key_points),
                action_items_count=len(result.action_items),
                sentiment=result.sentiment,
                **ctx,
            )

        except NLPError as exc:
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
            logger.error("nlp_mark_failed_error", error=str(exc), **ctx)

        logger.error("nlp_failed", event_type="nlp.failed", reason=reason, **ctx)

        try:
            await self._send_webhook(
                webhook_url,
                webhook_secret,
                event_type="job.failed",
                ai_job_id=ai_job_id,
                backend_job_id=ctx.get("backend_job_id", ""),
                tenant_id=ctx.get("tenant_id", ""),
                status=JobStatus.FAILED,
                extra={"stage": "nlp", "reason": reason},
            )
        except Exception as exc:
            logger.error("nlp_failed_webhook_error", error=str(exc), **ctx)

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

    from meeting_ai.infra.logging import configure_logging
    from meeting_ai.services.storage.adapters import FsspecStorageAdapter
    from meeting_ai.settings import settings

    from ..adapters.openrouter_summariser import OpenRouterSummariser
    from ..adapters.redis_queue import RedisNLPQueue

    configure_logging()
    r = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    queue = RedisNLPQueue(r, settings.NLP_QUEUE_KEY)
    next_queue = RedisNLPQueue(r, settings.ORCHESTRATOR_QUEUE_KEY)
    summariser = OpenRouterSummariser(
        api_key=settings.OPENROUTER_API_KEY,
        model=settings.OPENROUTER_NLP_MODEL,
        base_url=settings.OPENROUTER_BASE_URL,
    )
    job_state = RedisJobStateAdapter(r, settings.JOB_TTL)
    webhook = HttpWebhookAdapter(
        timeout_seconds=settings.WEBHOOK_TIMEOUT,
        max_retries=settings.WEBHOOK_MAX_RETRIES,
    )
    worker = NLPWorker(
        queue=queue,
        next_queue=next_queue,
        summariser=summariser,
        job_state=job_state,
        callback=webhook,
        storage=FsspecStorageAdapter(settings.STORAGE_URL),
        poll_timeout_seconds=settings.WORKER_POLL_TIMEOUT,
    )
    stop_event = asyncio.Event()
    await worker.run(stop_event)


def main() -> None:
    asyncio.run(_run_standalone())


if __name__ == "__main__":
    main()
