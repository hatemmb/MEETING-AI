"""Unit tests for NLPWorker and AnthropicSummariser — mocked Anthropic client."""
from __future__ import annotations

import asyncio
import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from ngn_ai.services.ingestion.domain.status import JobStatus
from ngn_ai.services.nlp.adapters.anthropic_summariser import AnthropicSummariser
from ngn_ai.services.nlp.application.worker import NLPWorker
from ngn_ai.services.nlp.domain.errors import SummarisationAPIError
from ngn_ai.services.nlp.domain.models import ActionItem, MeetingSummary, NLPTask

# ─── AnthropicSummariser unit tests ──────────────────────────────────────────

_VALID_RESPONSE = {
    "summary": "The team discussed Q3 targets.",
    "key_points": ["Budget approved", "Launch delayed to October"],
    "action_items": [{"task": "Send report", "owner": "Alice", "due_date": "2025-07-01"}],
    "sentiment": "neutral",
}


@pytest.mark.asyncio
async def test_anthropic_summariser_parses_valid_response() -> None:
    mock_content = MagicMock()
    mock_content.text = json.dumps(_VALID_RESPONSE)

    mock_usage = MagicMock()
    mock_usage.input_tokens = 100
    mock_usage.output_tokens = 200

    mock_response = MagicMock()
    mock_response.content = [mock_content]
    mock_response.usage = mock_usage

    with patch("anthropic.AsyncAnthropic") as mock_cls:
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = mock_response
        mock_cls.return_value = mock_client

        summariser = AnthropicSummariser(api_key="test-key", model="claude-test")
        task = NLPTask(ai_job_id=str(uuid4()), transcript="Meeting transcript here.")
        result = await summariser.summarise(task)

    assert result.summary == "The team discussed Q3 targets."
    assert len(result.key_points) == 2
    assert result.action_items[0].owner == "Alice"
    assert result.sentiment == "neutral"


@pytest.mark.asyncio
async def test_anthropic_summariser_raises_on_invalid_json() -> None:
    mock_content = MagicMock()
    mock_content.text = "not valid json at all"

    mock_usage = MagicMock()
    mock_usage.input_tokens = 10
    mock_usage.output_tokens = 5

    mock_response = MagicMock()
    mock_response.content = [mock_content]
    mock_response.usage = mock_usage

    with patch("anthropic.AsyncAnthropic") as mock_cls:
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = mock_response
        mock_cls.return_value = mock_client

        summariser = AnthropicSummariser(api_key="test-key", model="claude-test")
        task = NLPTask(ai_job_id="job-1", transcript="Some transcript.")
        with pytest.raises(SummarisationAPIError, match="non-JSON"):
            await summariser.summarise(task)


# ─── NLPWorker unit tests ─────────────────────────────────────────────────────


def _make_event(**overrides: Any) -> dict:
    base = {
        "ai_job_id": str(uuid4()),
        "backend_job_id": str(uuid4()),
        "tenant_id": str(uuid4()),
        "webhook_url": "https://example.com/wh",
        "webhook_secret": "secret123",
        "audio_ref": {"presigned_url": "https://storage.example.com/audio.mp3"},
        "transcript": "Alice: Good morning. Bob: Morning!",
        "diarization": None,
        "nlp_result": None,
    }
    base.update(overrides)
    return base


@pytest.fixture
def nlp_deps() -> dict:
    return {
        "queue": AsyncMock(),
        "next_queue": AsyncMock(),
        "summariser": AsyncMock(),
        "job_state": AsyncMock(),
        "callback": AsyncMock(),
    }


def make_nlp_worker(deps: dict) -> NLPWorker:
    return NLPWorker(
        queue=deps["queue"],
        next_queue=deps["next_queue"],
        summariser=deps["summariser"],
        job_state=deps["job_state"],
        callback=deps["callback"],
        poll_timeout_seconds=5,
    )


@pytest.mark.asyncio
async def test_nlp_worker_happy_path(nlp_deps: dict) -> None:
    event = _make_event()
    summary = MeetingSummary(
        summary="Great meeting.",
        key_points=["Point A"],
        action_items=[ActionItem(task="Follow up", owner="Bob")],
        sentiment="positive",
    )
    nlp_deps["summariser"].summarise.return_value = summary

    worker = make_nlp_worker(nlp_deps)
    await worker._process_event(event)

    # State: NLP_STARTED published
    update_args = [c.args[1] for c in nlp_deps["job_state"].update_status.call_args_list]
    assert JobStatus.NLP_STARTED in update_args

    # Enriched event forwarded to next queue
    published = nlp_deps["next_queue"].publish.call_args[0][0]
    assert published["nlp_result"]["summary"] == "Great meeting."
    assert published["nlp_result"]["sentiment"] == "positive"


@pytest.mark.asyncio
async def test_nlp_worker_failure_marks_failed(nlp_deps: dict) -> None:
    event = _make_event()
    nlp_deps["summariser"].summarise.side_effect = SummarisationAPIError("j1", "rate limit")

    worker = make_nlp_worker(nlp_deps)
    await worker._process_event(event)

    statuses = [c.args[1] for c in nlp_deps["job_state"].update_status.call_args_list]
    assert JobStatus.FAILED in statuses
    nlp_deps["next_queue"].publish.assert_not_called()


@pytest.mark.asyncio
async def test_nlp_worker_stops_cleanly(nlp_deps: dict) -> None:
    nlp_deps["queue"].consume.return_value = None
    worker = make_nlp_worker(nlp_deps)
    stop = asyncio.Event()
    stop.set()
    await asyncio.wait_for(worker.run(stop), timeout=2.0)
