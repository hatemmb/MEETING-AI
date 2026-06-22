from __future__ import annotations

from abc import ABC, abstractmethod

from ngn_ai.services.ingestion.domain.job_state import JobState
from ngn_ai.services.ingestion.domain.status import JobStatus


class JobStatePort(ABC):
    @abstractmethod
    async def create(self, job: JobState) -> JobState:
        ...

    @abstractmethod
    async def update_status(self, ai_job_id: str, status: JobStatus) -> JobState | None:
        ...

    @abstractmethod
    async def get(self, ai_job_id: str) -> JobState | None:
        ...
