"""ASR worker — second stage of the processing pipeline.

Consumes events from the ASR queue, calls OpenRouter to transcribe the
audio, enriches the event envelope with the transcript, and publishes to
the diarization queue.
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

from ..domain.errors import ASRError
from ..domain.models import AudioRef
from ..ports.queue import ASRQueueConsumerPort, ASRQueuePublisherPort
from ..ports.transcriber import TranscriberPort

logger = structlog.get_logger()


class ASRWorker:
    def __init__(
        self,
        queue: ASRQueueConsumerPort,
        next_queue: ASRQueuePublisherPort,
        transcriber: TranscriberPort,
        job_state: RedisJobStateAdapter,
        callback: HttpWebhookAdapter,
        storage: StoragePort,
        *,
        poll_timeout_seconds: int,
    ) -> None:
        self.queue = queue
        self.next_queue = next_queue
        self.transcriber = transcriber
        self.job_state = job_state
        self.callback = callback
        self.storage = storage
        self.poll_timeout_seconds = poll_timeout_seconds

    async def run(self, stop_event: asyncio.Event) -> None:
        logger.info("asr_worker_started", event_type="worker.started", stage="asr")

        while not stop_event.is_set():
            try:
                event = await self.queue.consume(timeout_seconds=self.poll_timeout_seconds)
                if event is None:
                    continue
                await self._process_event(event)
            except Exception as exc:
                logger.error(
                    "asr_worker_loop_error",
                    event_type="worker.error",
                    stage="asr",
                    error=str(exc),
                )
                await asyncio.sleep(1)

        logger.info("asr_worker_stopped", event_type="worker.stopped", stage="asr")

    async def _process_event(self, event: dict[str, Any]) -> None:
        ai_job_id = str(event["ai_job_id"])
        backend_job_id = str(event["backend_job_id"])
        tenant_id = str(event["tenant_id"])
        webhook_url = str(event["webhook_url"])
        webhook_secret = str(event["webhook_secret"])
        language_hint: str | None = event.get("language_hint")

        ctx = {
            "ai_job_id": ai_job_id,
            "backend_job_id": backend_job_id,
            "tenant_id": tenant_id,
            "stage": "asr",
        }

        try:
            await self.job_state.update_status(ai_job_id, JobStatus.ASR_STARTED)
            await self._send_webhook(
                webhook_url,
                webhook_secret,
                event_type="asr.started",
                ai_job_id=ai_job_id,
                backend_job_id=backend_job_id,
                tenant_id=tenant_id,
                status=JobStatus.ASR_STARTED,
            )
            logger.info("asr_started", event_type="asr.started", **ctx)

            audio_ref = AudioRef.from_dict(event.get("audio_ref", {}))
            result = await self.transcriber.transcribe(audio_ref, language_hint=language_hint)

            storage_key = await self.storage.save_transcript(ai_job_id, result.transcript)

            await self.job_state.update_status(ai_job_id, JobStatus.ASR_COMPLETED)
            await self._send_webhook(
                webhook_url,
                webhook_secret,
                event_type="asr.completed",
                ai_job_id=ai_job_id,
                backend_job_id=backend_job_id,
                tenant_id=tenant_id,
                status=JobStatus.ASR_COMPLETED,
                extra={"transcript_length": len(result.transcript), "storage_key": storage_key},
            )
            logger.info(
                "asr_completed",
                event_type="asr.completed",
                transcript_length=len(result.transcript),
                **ctx,
            )

            enriched = {**event, "transcript": result.transcript}
            await self.next_queue.publish(enriched)

        except ASRError as exc:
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
            logger.error("asr_mark_failed_error", error=str(exc), **ctx)

        logger.error("asr_failed", event_type="asr.failed", reason=reason, **ctx)

        try:
            await self._send_webhook(
                webhook_url,
                webhook_secret,
                event_type="job.failed",
                ai_job_id=ai_job_id,
                backend_job_id=ctx.get("backend_job_id", ""),
                tenant_id=ctx.get("tenant_id", ""),
                status=JobStatus.FAILED,
                extra={"stage": "asr", "reason": reason},
            )
        except Exception as exc:
            logger.error("asr_failed_webhook_error", error=str(exc), **ctx)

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

    from ..adapters.openrouter_transcriber import OpenRouterTranscriber
    from ..adapters.redis_queue import RedisASRQueue

    configure_logging()
    r = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    queue = RedisASRQueue(r, settings.ASR_QUEUE_KEY)
    diarization_queue = RedisASRQueue(r, settings.DIARIZATION_QUEUE_KEY)
    transcriber = OpenRouterTranscriber(
        api_key=settings.OPENROUTER_API_KEY,
        model=settings.OPENROUTER_ASR_MODEL,
        base_url=settings.OPENROUTER_BASE_URL,
    )
    job_state = RedisJobStateAdapter(r, settings.JOB_TTL)
    webhook = HttpWebhookAdapter(
        timeout_seconds=settings.WEBHOOK_TIMEOUT,
        max_retries=settings.WEBHOOK_MAX_RETRIES,
    )
    worker = ASRWorker(
        queue=queue,
        next_queue=diarization_queue,
        transcriber=transcriber,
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
