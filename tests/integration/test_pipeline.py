"""Integration test for the full 5-stage pipeline.

Uses fakeredis so no real Redis needed. External APIs (OpenRouter) are mocked.
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock
from uuid import uuid4

import fakeredis
import pytest

from meeting_ai.services.asr.adapters.redis_queue import RedisASRQueue
from meeting_ai.services.asr.application.worker import ASRWorker
from meeting_ai.services.asr.domain.models import TranscriptionResult
from meeting_ai.services.diarization.adapters.redis_queue import RedisDiarizationQueue
from meeting_ai.services.diarization.adapters.stub_diarizer import StubDiarizer
from meeting_ai.services.diarization.application.worker import DiarizationWorker
from meeting_ai.services.ingestion.adapters.http_webhook import HttpWebhookAdapter
from meeting_ai.services.ingestion.adapters.redis_job_state import RedisJobStateAdapter
from meeting_ai.services.ingestion.adapters.redis_queue import RedisQueueAdapter
from meeting_ai.services.ingestion.application.commands import CreateJobCommand
from meeting_ai.services.ingestion.application.service import IngestionService
from meeting_ai.services.ingestion.application.worker import IngestionWorker
from meeting_ai.services.ingestion.domain.status import JobStatus
from meeting_ai.services.nlp.adapters.redis_queue import RedisNLPQueue
from meeting_ai.services.nlp.application.worker import NLPWorker
from meeting_ai.services.nlp.domain.models import ActionItem, MeetingSummary
from meeting_ai.services.orchestrator.adapters.redis_queue import RedisOrchestratorQueue
from meeting_ai.services.orchestrator.application.worker import OrchestratorWorker


@pytest.fixture
def fake_server() -> fakeredis.FakeServer:
    return fakeredis.FakeServer()


@pytest.fixture
def fake_redis(fake_server: fakeredis.FakeServer) -> fakeredis.FakeAsyncRedis:
    return fakeredis.FakeAsyncRedis(server=fake_server, decode_responses=True)


@pytest.mark.asyncio
async def test_full_pipeline_happy_path(fake_redis: fakeredis.FakeAsyncRedis) -> None:
    """
    Verifies that a job submitted to IngestionService flows through all five
    pipeline stages and ends in COMPLETED state with NLP results populated.
    """

    # ── Build all queues backed by the same fakeredis server ─────────────────
    ingestion_q = RedisQueueAdapter(fake_redis, "ingestion:queue:jobs")
    asr_q = RedisASRQueue(fake_redis, "asr:queue:jobs")
    diarization_q = RedisDiarizationQueue(fake_redis, "diarization:queue:jobs")
    nlp_q = RedisNLPQueue(fake_redis, "nlp:queue:jobs")
    nlp_pub = RedisNLPQueue(fake_redis, "orchestrator:queue:jobs")
    orchestrator_q = RedisOrchestratorQueue(fake_redis, "orchestrator:queue:jobs")

    job_state = RedisJobStateAdapter(fake_redis, ttl_seconds=3600)

    # Webhook delivery is mocked — we don't want real HTTP calls
    mock_webhook = AsyncMock(spec=HttpWebhookAdapter)

    # ── Mock OpenRouter transcription ─────────────────────────────────────────
    mock_transcriber = AsyncMock()
    mock_transcriber.transcribe.return_value = TranscriptionResult(
        transcript="Alice: Welcome everyone. Bob: Thanks for having us."
    )

    # ── Mock storage (no real filesystem in tests) ────────────────────────────
    mock_storage = AsyncMock()
    mock_storage.save_transcript = AsyncMock(return_value="transcripts/test/transcript.txt")
    mock_storage.save_summary = AsyncMock(return_value="summaries/test/summary.json")

    # ── Mock OpenRouter summarisation (Gemini) ────────────────────────────────
    mock_summariser = AsyncMock()
    mock_summariser.summarise.return_value = MeetingSummary(
        summary="Kick-off meeting with introductions.",
        key_points=["Team welcomed", "Agenda reviewed"],
        action_items=[ActionItem(task="Send notes", owner="Alice")],
        sentiment="positive",
    )

    # ── Build workers ─────────────────────────────────────────────────────────
    stop = asyncio.Event()
    poll = 1  # short poll for tests

    workers = [
        IngestionWorker(
            queue=ingestion_q,
            next_queue=asr_q,
            job_state=job_state,
            callback=mock_webhook,
            poll_timeout_seconds=poll,
        ),
        ASRWorker(
            queue=asr_q,
            next_queue=diarization_q,
            transcriber=mock_transcriber,
            job_state=job_state,
            callback=mock_webhook,
            storage=mock_storage,
            poll_timeout_seconds=poll,
        ),
        DiarizationWorker(
            queue=diarization_q,
            next_queue=nlp_q,
            diarizer=StubDiarizer(),
            job_state=job_state,
            callback=mock_webhook,
            poll_timeout_seconds=poll,
        ),
        NLPWorker(
            queue=nlp_q,
            next_queue=nlp_pub,
            summariser=mock_summariser,
            job_state=job_state,
            callback=mock_webhook,
            storage=mock_storage,
            poll_timeout_seconds=poll,
        ),
        OrchestratorWorker(
            queue=orchestrator_q,
            job_state=job_state,
            callback=mock_webhook,
            poll_timeout_seconds=poll,
        ),
    ]

    # ── Submit a job ──────────────────────────────────────────────────────────
    service = IngestionService(job_state, ingestion_q)
    cmd = CreateJobCommand(
        backend_job_id=str(uuid4()),
        tenant_id=str(uuid4()),
        audio_ref={"presigned_url": "https://storage.example.com/audio.mp3"},
        language_hint="en",
        chunk_manifest=None,
        webhook_url="https://example.com/webhook",
        webhook_secret="supersecret",
    )
    created_job = await service.create_job(cmd)
    ai_job_id = created_job.ai_job_id

    # ── Run all workers once (process one event each) ─────────────────────────
    tasks = [asyncio.create_task(w.run(stop)) for w in workers]

    # Give the pipeline enough time to process all 5 stages
    await asyncio.sleep(0.5)
    stop.set()

    for task in tasks:
        try:
            await asyncio.wait_for(task, timeout=3.0)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            task.cancel()

    # ── Assert final state ────────────────────────────────────────────────────
    final_state = await job_state.get(ai_job_id)
    assert final_state is not None
    assert final_state.status == JobStatus.COMPLETED, (
        f"Expected COMPLETED but got {final_state.status}"
    )

    # ── Assert webhook was called with job.completed payload ──────────────────
    webhook_calls = mock_webhook.send_event.call_args_list
    event_types = [call.args[2]["event_type"] for call in webhook_calls]

    assert "job.started" in event_types
    assert "asr.started" in event_types
    assert "asr.completed" in event_types
    assert "diarization.started" in event_types
    assert "diarization.completed" in event_types
    assert "nlp.started" in event_types
    assert "job.completed" in event_types

    # ── Assert final webhook payload contains NLP results ─────────────────────
    completed_call = next(
        call for call in webhook_calls if call.args[2]["event_type"] == "job.completed"
    )
    result_payload = completed_call.args[2]["result"]
    assert result_payload["nlp"]["summary"] == "Kick-off meeting with introductions."
    assert result_payload["nlp"]["sentiment"] == "positive"
    assert result_payload["transcript"] == "Alice: Welcome everyone. Bob: Thanks for having us."
    assert result_payload["diarization"]["is_stub"] is True
