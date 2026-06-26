from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from .status import JobStatus


@dataclass(slots=True)
class JobState:
    ai_job_id: str
    backend_job_id: str
    tenant_id: str
    status: JobStatus
    created_at: datetime
    updated_at: datetime
    audio_ref: dict[str, Any]
    retry_count: int = 0

    @classmethod
    def queued(
        cls,
        *,
        ai_job_id: str,
        backend_job_id: str,
        tenant_id: str,
        audio_ref: dict[str, Any],
    ) -> "JobState":
        now = datetime.now(timezone.utc)
        return cls(
            ai_job_id=ai_job_id,
            backend_job_id=backend_job_id,
            tenant_id=tenant_id,
            status=JobStatus.QUEUED,
            created_at=now,
            updated_at=now,
            audio_ref=audio_ref,
            retry_count=0,
        )
