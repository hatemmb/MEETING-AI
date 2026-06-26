"""Unit tests for ASRWorker — mocks OpenRouter so no real API key needed."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from meeting_ai.services.asr.application.worker import ASRWorker
from meeting_ai.services.asr.domain.errors import TranscriptionAPIError
from meeting_ai.services.asr.domain.models import TranscriptionResult
from meeting_ai.services.ingestion.domain.status import JobStatus


def _make_event(**overrides: Any) -> dict:
    base = {
        "ai_job_id": str(uuid4()),
        "backend_job_id": str(uuid4()),
        "tenant_id": str(uuid4()),
        "webhook_url": "https://example.com/wh",
        "webhook_secret": "secret123",
        "audio_ref": {"presigned_url": "https://storage.example.com/audio.mp3"},
        "language_hint": "en",
        "transcript": None,
        "diarization": None,
        "nlp_result": None,
    }
    base.update(overrides)
    return base


@pytest.fixture
def worker_deps() -> dict:
    queue = AsyncMock()
    next_queue = AsyncMock()
    transcriber = AsyncMock()
    job_state = AsyncMock()
    callback = AsyncMock()
    storage = AsyncMock()
    storage.save_transcript = AsyncMock(return_value="transcripts/test/transcript.txt")
    return {
        "queue": queue,
        "next_queue": next_queue,
        "transcriber": transcriber,
        "job_state": job_state,
        "callback": callback,
        "storage": storage,
    }


def make_worker(deps: dict) -> ASRWorker:
    return ASRWorker(
        queue=deps["queue"],
        next_queue=deps["next_queue"],
        transcriber=deps["transcriber"],
        job_state=deps["job_state"],
        callback=deps["callback"],
        storage=deps["storage"],
        poll_timeout_seconds=5,
    )


@pytest.mark.asyncio
async def test_asr_worker_happy_path(worker_deps: dict) -> None:
    event = _make_event()
    transcript_text = "Hello world, this is a test meeting."

    worker_deps["transcriber"].transcribe.return_value = TranscriptionResult(
        transcript=transcript_text
    )

    worker = make_worker(worker_deps)
    await worker._process_event(event)

    # State transitions: ASR_STARTED → ASR_COMPLETED
    calls = [c.args for c in worker_deps["job_state"].update_status.call_args_list]
    assert calls[0][1] == JobStatus.ASR_STARTED
    assert calls[1][1] == JobStatus.ASR_COMPLETED

    # Event published to next queue with transcript
    published = worker_deps["next_queue"].publish.call_args[0][0]
    assert published["transcript"] == transcript_text

    # Two webhook calls: asr.started and asr.completed
    assert worker_deps["callback"].send_event.call_count == 2


@pytest.mark.asyncio
async def test_asr_worker_api_failure_marks_job_failed(worker_deps: dict) -> None:
    event = _make_event()
    ai_job_id = event["ai_job_id"]

    worker_deps["transcriber"].transcribe.side_effect = TranscriptionAPIError(
        ai_job_id, "upstream 500"
    )

    worker = make_worker(worker_deps)
    await worker._process_event(event)

    # Job marked FAILED
    calls = worker_deps["job_state"].update_status.call_args_list
    update_calls = [(c.args[0], c.args[1]) for c in calls]
    statuses = [s for _, s in update_calls]
    assert JobStatus.FAILED in statuses

    # Nothing published to downstream queue
    worker_deps["next_queue"].publish.assert_not_called()


@pytest.mark.asyncio
async def test_asr_worker_loop_stops_on_stop_event(worker_deps: dict) -> None:
    worker_deps["queue"].consume.return_value = None
    worker = make_worker(worker_deps)

    stop_event = asyncio.Event()
    stop_event.set()  # stop immediately

    await asyncio.wait_for(worker.run(stop_event), timeout=2.0)
    # Should exit without hanging
