from abc import ABC, abstractmethod
from typing import Optional
from uuid import UUID

from ngn_ai.services.ingestion.domain.models import IngestionJob


class JobRepository(ABC):
    @abstractmethod
    async def create(self, job: IngestionJob) -> IngestionJob:
        ...

    @abstractmethod
    async def get(self, job_id: UUID) -> Optional[IngestionJob]:
        ...
