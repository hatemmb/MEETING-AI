from datetime import datetime
from uuid import UUID, uuid4
from pydantic import BaseModel, Field
from typing import Any, Dict

class DomainEvent(BaseModel):
    event_id: UUID = Field(default_factory=uuid4)
    occurred_at: datetime = Field(default_factory=datetime.utcnow)
    job_id: UUID

class JobCreatedEvent(DomainEvent):
    file_path: str
    bucket: str

class JobStartedEvent(DomainEvent):
    pass

class TranscriptionCompletedEvent(DomainEvent):
    transcript_path: str

class DiarizationCompletedEvent(DomainEvent):
    diarization_path: str

class NLPCompletedEvent(DomainEvent):
    summary_path: str
    action_items_path: str

class JobCompletedEvent(DomainEvent):
    final_result_path: str

class JobFailedEvent(DomainEvent):
    reason: str
