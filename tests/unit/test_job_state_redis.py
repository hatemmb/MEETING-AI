"""Unit tests for RedisJobStateAdapter using fakeredis."""

from __future__ import annotations

from uuid import uuid4

import fakeredis
import pytest

from meeting_ai.services.ingestion.adapters.redis_job_state import RedisJobStateAdapter
from meeting_ai.services.ingestion.domain.job_state import JobState
from meeting_ai.services.ingestion.domain.status import JobStatus


@pytest.fixture
def adapter() -> RedisJobStateAdapter:
    r = fakeredis.FakeAsyncRedis(decode_responses=True)
    return RedisJobStateAdapter(r, ttl_seconds=3600)


def _make_job() -> JobState:
    return JobState.queued(
        ai_job_id=str(uuid4()),
        backend_job_id=str(uuid4()),
        tenant_id=str(uuid4()),
        audio_ref={"bucket": "b", "key": "k"},
    )


@pytest.mark.asyncio
async def test_create_and_get(adapter: RedisJobStateAdapter) -> None:
    job = _make_job()
    created = await adapter.create(job)
    assert created.ai_job_id == job.ai_job_id
    assert created.status == JobStatus.QUEUED

    fetched = await adapter.get(job.ai_job_id)
    assert fetched is not None
    assert fetched.ai_job_id == job.ai_job_id
    assert fetched.status == JobStatus.QUEUED


@pytest.mark.asyncio
async def test_update_status(adapter: RedisJobStateAdapter) -> None:
    job = _make_job()
    await adapter.create(job)

    updated = await adapter.update_status(job.ai_job_id, JobStatus.ASR_STARTED)
    assert updated is not None
    assert updated.status == JobStatus.ASR_STARTED


@pytest.mark.asyncio
async def test_get_nonexistent_returns_none(adapter: RedisJobStateAdapter) -> None:
    result = await adapter.get("does-not-exist")
    assert result is None


@pytest.mark.asyncio
async def test_idempotent_create_returns_existing(adapter: RedisJobStateAdapter) -> None:
    job = _make_job()
    first = await adapter.create(job)

    # Create a second job with the same backend_job_id
    second_attempt = JobState.queued(
        ai_job_id=str(uuid4()),  # different ai_job_id
        backend_job_id=job.backend_job_id,  # same backend_job_id
        tenant_id=job.tenant_id,
        audio_ref=job.audio_ref,
    )
    result = await adapter.create(second_attempt)
    assert result.ai_job_id == first.ai_job_id  # returned existing


@pytest.mark.asyncio
async def test_full_status_lifecycle(adapter: RedisJobStateAdapter) -> None:
    job = _make_job()
    await adapter.create(job)

    for status in [
        JobStatus.STARTED,
        JobStatus.ASR_STARTED,
        JobStatus.ASR_COMPLETED,
        JobStatus.DIARIZATION_STARTED,
        JobStatus.DIARIZATION_COMPLETED,
        JobStatus.NLP_STARTED,
        JobStatus.COMPLETED,
    ]:
        updated = await adapter.update_status(job.ai_job_id, status)
        assert updated is not None
        assert updated.status == status
