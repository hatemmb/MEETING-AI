from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel


class JobStatus(str, Enum):
    PENDING = "PENDING"
    TRANSCRIBING = "TRANSCRIBING"
    DIARIZING = "DIARIZING"
    NLP_PROCESSING = "NLP_PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class CreateJobRequest(BaseModel):
    meeting_name: str
    participant_count: Optional[int] = None
    language: str = "en-US"


class JobResponse(BaseModel):
    job_id: UUID
    status: JobStatus
    created_at: datetime
    updated_at: datetime
    metadata: dict[str, Any] = {}
