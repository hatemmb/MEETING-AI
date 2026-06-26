from __future__ import annotations

import pytest

from meeting_ai.services.diarization.adapters.stub_diarizer import StubDiarizer
from meeting_ai.services.diarization.domain.models import DiarizationTask


@pytest.mark.asyncio
async def test_stub_diarizer_is_marked_stub() -> None:
    diarizer = StubDiarizer()
    task = DiarizationTask(ai_job_id="job-1", transcript="Hello everyone.")
    result = await diarizer.diarize(task)

    assert result.is_stub is True


@pytest.mark.asyncio
async def test_stub_diarizer_returns_empty_speakers() -> None:
    # no real diarization yet, so speakers and segments are empty
    diarizer = StubDiarizer()
    task = DiarizationTask(ai_job_id="job-2", transcript="Test.")
    result = await diarizer.diarize(task)

    assert result.speakers == []
    assert result.segments == []


@pytest.mark.asyncio
async def test_stub_diarizer_to_dict() -> None:
    diarizer = StubDiarizer()
    task = DiarizationTask(ai_job_id="job-3", transcript="Test.")
    result = await diarizer.diarize(task)
    d = result.to_dict()

    assert d["is_stub"] is True
    assert isinstance(d["speakers"], list)
    assert isinstance(d["segments"], list)
