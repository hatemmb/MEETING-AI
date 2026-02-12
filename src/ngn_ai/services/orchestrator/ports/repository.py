from abc import ABC, abstractmethod
from typing import Optional
from uuid import UUID

from ngn_ai.services.orchestrator.domain.models import JobState


class StateRepository(ABC):
    @abstractmethod
    async def save(self, state: JobState) -> None:
        ...

    @abstractmethod
    async def get(self, job_id: UUID) -> Optional[JobState]:
        ...
