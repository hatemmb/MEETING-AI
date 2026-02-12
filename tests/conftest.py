import pytest_asyncio
from httpx import AsyncClient

from ngn_ai.main import app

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
    
    # Mock dependency injection for tests if needed
    # Or use real app context.
    
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client
