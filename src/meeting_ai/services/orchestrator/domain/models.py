from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True, frozen=True)
class CompletedJob:
    """Represents a fully processed job arriving at the orchestrator."""

    ai_job_id: str
    backend_job_id: str
    tenant_id: str
    webhook_url: str
    webhook_secret: str
    transcript: str
    diarization: dict[str, Any] | None
    nlp_result: dict[str, Any] | None

    @classmethod
    def from_event(cls, event: dict[str, Any]) -> "CompletedJob":
        return cls(
            ai_job_id=str(event["ai_job_id"]),
            backend_job_id=str(event["backend_job_id"]),
            tenant_id=str(event["tenant_id"]),
            webhook_url=str(event["webhook_url"]),
            webhook_secret=str(event["webhook_secret"]),
            transcript=str(event.get("transcript", "")),
            diarization=event.get("diarization"),
            nlp_result=event.get("nlp_result"),
        )
