from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True, frozen=True)
class DiarizationResult:
    # is_stub=True until we implement real diarization
    speakers: list[dict[str, Any]]
    segments: list[dict[str, Any]]
    is_stub: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "speakers": self.speakers,
            "segments": self.segments,
            "is_stub": self.is_stub,
        }


@dataclass(slots=True)
class DiarizationTask:
    ai_job_id: str
    transcript: str
    language_hint: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)
