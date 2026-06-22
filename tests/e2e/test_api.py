"""E2E tests for the FastAPI endpoints.

These use httpx.AsyncClient against the real app with fakeredis injected.
No real Redis, OpenRouter, or Anthropic is required.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_live_endpoint(async_client: AsyncClient) -> None:
    response = await async_client.get("/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "live"


@pytest.mark.asyncio
async def test_health_ready_endpoint(async_client: AsyncClient) -> None:
    response = await async_client.get("/health/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"


@pytest.mark.asyncio
async def test_version_endpoint(async_client: AsyncClient) -> None:
    response = await async_client.get("/version")
    assert response.status_code == 200
    assert "version" in response.json()


@pytest.mark.asyncio
async def test_jobs_validation_rejects_invalid_uuid(async_client: AsyncClient) -> None:
    response = await async_client.post(
        "/api/v1/jobs",
        json={
            "backend_job_id": "not-a-uuid",
            "tenant_id": "22222222-2222-2222-2222-222222222222",
            "audio_ref": {"bucket": "meetings", "key": "audio.mp3"},
            "webhook_url": "https://example.com/webhook",
            "webhook_secret": "supersecret",
        },
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_jobs_validation_rejects_internal_webhook(async_client: AsyncClient) -> None:
    response = await async_client.post(
        "/api/v1/jobs",
        json={
            "backend_job_id": "11111111-1111-1111-1111-111111111111",
            "tenant_id": "22222222-2222-2222-2222-222222222222",
            "audio_ref": {"bucket": "meetings", "key": "audio.mp3"},
            "webhook_url": "http://localhost/steal-data",
            "webhook_secret": "supersecret",
        },
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_jobs_validation_rejects_missing_audio_ref(async_client: AsyncClient) -> None:
    response = await async_client.post(
        "/api/v1/jobs",
        json={
            "backend_job_id": "11111111-1111-1111-1111-111111111111",
            "tenant_id": "22222222-2222-2222-2222-222222222222",
            "audio_ref": {},  # neither bucket/key nor presigned_url
            "webhook_url": "https://example.com/webhook",
            "webhook_secret": "supersecret",
        },
    )
    assert response.status_code == 422
