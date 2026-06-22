"""Unit tests for the diarization stub — verifies it is transparently a stub."""

from __future__ import annotations

import pytest

from ngn_ai.services.diarization.adapters.stub_diarizer import StubDiarizer
from ngn_ai.services.diarization.domain.models import DiarizationTask


@pytest.mark.asyncio
async def test_stub_diarizer_returns_single_speaker_result() -> None:
    diarizer = StubDiarizer()
    task = DiarizationTask(ai_job_id="job-1", transcript="Hello everyone.")
    result = await diarizer.diarize(task)

    assert result.is_stub is True
    assert len(result.speakers) == 1
    assert result.speakers[0]["id"] == "SPEAKER_00"
    assert len(result.segments) == 1
    assert result.segments[0]["text"] == "Hello everyone."


@pytest.mark.asyncio
async def test_stub_diarizer_result_serialises_cleanly() -> None:
    diarizer = StubDiarizer()
    task = DiarizationTask(ai_job_id="job-2", transcript="Test.")
    result = await diarizer.diarize(task)
    d = result.to_dict()

    assert "is_stub" in d
    assert d["is_stub"] is True
    assert isinstance(d["speakers"], list)
    assert isinstance(d["segments"], list)
