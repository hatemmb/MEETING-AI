"""Shared pytest fixtures.

All tests use fakeredis so no live Redis is required.

E2E tests inject app.state directly (bypassing the full ASGI lifespan) so
no real Redis / OpenRouter / Anthropic connection is made.  Integration tests
build workers directly from adapters backed by the same FakeServer.
"""

from __future__ import annotations

from typing import AsyncGenerator

import fakeredis
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from meeting_ai.main import app
from meeting_ai.services.ingestion.adapters.redis_job_state import RedisJobStateAdapter
from meeting_ai.services.ingestion.adapters.redis_queue import RedisQueueAdapter
from meeting_ai.services.ingestion.application.service import IngestionService
from meeting_ai.settings import settings


@pytest.fixture
def fake_redis_server() -> fakeredis.FakeServer:
    """One FakeServer per test so each test starts clean."""
    return fakeredis.FakeServer()


@pytest.fixture
def fake_redis(fake_redis_server: fakeredis.FakeServer) -> fakeredis.FakeAsyncRedis:
    return fakeredis.FakeAsyncRedis(server=fake_redis_server, decode_responses=True)


@pytest_asyncio.fixture
async def async_client(
    fake_redis: fakeredis.FakeAsyncRedis,
) -> AsyncGenerator[AsyncClient, None]:
    """Thin HTTP client against the FastAPI app with state pre-populated.

    We bypass the lifespan (which would need real Redis) and instead inject
    the dependencies the routes actually use into app.state directly.
    """
    ingestion_queue = RedisQueueAdapter(fake_redis, settings.INGESTION_QUEUE_KEY)
    job_state = RedisJobStateAdapter(fake_redis, settings.JOB_TTL)

    app.state.redis = fake_redis
    app.state.ingestion_service = IngestionService(job_state, ingestion_queue)

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        yield client

    # Reset state so other fixtures don't bleed across
    app.state.redis = None
    app.state.ingestion_service = None
