"""Unit tests for IngestionService — the core job creation business logic."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from meeting_ai.services.ingestion.application.commands import CreateJobCommand
from meeting_ai.services.ingestion.application.service import IngestionService
from meeting_ai.services.ingestion.domain.errors import QueuePublishError
from meeting_ai.services.ingestion.domain.job_state import JobState
from meeting_ai.services.ingestion.domain.status import JobStatus


def _make_command(**overrides: Any) -> CreateJobCommand:
    defaults = {
        "backend_job_id": str(uuid4()),
        "tenant_id": str(uuid4()),
        "audio_ref": {"bucket": "meetings", "key": "audio.mp3"},
        "language_hint": "en",
        "chunk_manifest": None,
        "webhook_url": "https://example.com/webhook",
        "webhook_secret": "supersecret123",
    }
    defaults.update(overrides)
    return CreateJobCommand(**defaults)


def _make_job_state(cmd: CreateJobCommand, *, ai_job_id: str | None = None) -> JobState:
    return JobState.queued(
        ai_job_id=ai_job_id or str(uuid4()),
        backend_job_id=cmd.backend_job_id,
        tenant_id=cmd.tenant_id,
        audio_ref=cmd.audio_ref,
    )


@pytest.mark.asyncio
async def test_create_job_returns_queued_state() -> None:
    cmd = _make_command()

    # create() must return the SAME job that was passed in (same ai_job_id)
    # so the service doesn't treat it as an idempotency hit.
    async def _passthrough(job: JobState) -> JobState:
        return job

    job_state_port = AsyncMock()
    job_state_port.create.side_effect = _passthrough

    queue_port = AsyncMock()

    service = IngestionService(job_state_port, queue_port)
    result = await service.create_job(cmd)

    assert result.status == JobStatus.QUEUED
    assert result.backend_job_id == cmd.backend_job_id
    job_state_port.create.assert_called_once()
    queue_port.publish.assert_called_once()


@pytest.mark.asyncio
async def test_create_job_idempotency_returns_existing_job() -> None:
    cmd = _make_command()
    existing_id = str(uuid4())
    existing_job = _make_job_state(cmd, ai_job_id=existing_id)

    job_state_port = AsyncMock()
    # create() returns a job with a DIFFERENT ai_job_id → idempotency hit
    job_state_port.create.return_value = existing_job

    queue_port = AsyncMock()

    service = IngestionService(job_state_port, queue_port)

    # Call create_job twice with the same command
    first = await service.create_job(cmd)
    second = await service.create_job(cmd)

    assert first.ai_job_id == second.ai_job_id == existing_id
    # Queue should only be published once (on the genuine creation),
    # but idempotency short-circuits before publish on second call
    # because job_state_port.create always returns existing_id != generated_id
    assert queue_port.publish.call_count == 0  # both hits returned existing


@pytest.mark.asyncio
async def test_create_job_marks_failed_when_queue_publish_fails() -> None:
    cmd = _make_command()

    # Simulate a fresh creation (ai_job_id matches the newly generated one).
    # We capture the ai_job_id by side-effecting on create.
    created_jobs: list[JobState] = []

    async def fake_create(job: JobState) -> JobState:
        created_jobs.append(job)
        return job  # same ai_job_id → not an idempotency hit

    job_state_port = AsyncMock()
    job_state_port.create.side_effect = fake_create
    job_state_port.update_status = AsyncMock()

    queue_port = AsyncMock()
    queue_port.publish.side_effect = RuntimeError("redis down")

    service = IngestionService(job_state_port, queue_port)

    with pytest.raises(QueuePublishError):
        await service.create_job(cmd)

    job_state_port.update_status.assert_called_once_with(
        created_jobs[0].ai_job_id, JobStatus.FAILED
    )
