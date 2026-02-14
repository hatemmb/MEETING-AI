from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.models import IngestionJob
from ..ports.repository import JobRepository as JobRepositoryPort


class JobRepository(JobRepositoryPort):
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, job: IngestionJob) -> IngestionJob:
        self.session.add(job)
        await self.session.flush()
        return job

    async def get(self, job_id: UUID) -> Optional[IngestionJob]:
        stmt = select(IngestionJob).where(IngestionJob.job_id == job_id)
        result = await self.session.execute(stmt)
        job: Optional[IngestionJob] = result.scalar_one_or_none()
        return job
