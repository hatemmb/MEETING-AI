import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from ngn_ai.main import app
from ngn_ai.di import get_container, AppProvider
from ngn_ai.infra.database import Base
from dishka.integrations.fastapi import setup_dishka
from dishka import make_async_container, Provider, Scope, provide
from typing import AsyncIterable
import pytest_asyncio

# Use in-memory sqlite for tests or separate test DB?
# The task says "Postgres for metadata".
# For unit tests, I might mock repo.
# For integration integration tests, I need real DB.

@pytest_asyncio.fixture(scope="session")
def event_loop():
    import asyncio
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()

# For E2E tests using httpx
@pytest_asyncio.fixture
async def async_client():
    from ngn_ai.infra.database import get_session
    
    # Mock dependency injection for tests if needed
    # Or use real app context.
    
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client
