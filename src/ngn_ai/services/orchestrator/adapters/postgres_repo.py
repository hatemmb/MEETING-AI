from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional
from uuid import UUID
from ..domain.models import JobState
from ..ports.repository import StateRepository

class PostgresStateRepository(StateRepository):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def save(self, state: JobState) -> None:
        self.session.add(state)
        # Flush to get ID if needed, but here ID is passed
        await self.session.flush()

    async def get(self, job_id: UUID) -> Optional[JobState]:
        return await self.session.get(JobState, job_id)
