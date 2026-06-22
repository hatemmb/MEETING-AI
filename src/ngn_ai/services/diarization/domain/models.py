from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True, frozen=True)
class DiarizationResult:
    """Output from the diarization stage.

    ``is_stub=True`` means no real speaker separation was performed.
    The transcript is passed through unchanged as a single-speaker block.
    See ARCHITECTURE.md § Diarization for the roadmap to a real implementation.
    """

    speakers: list[dict[str, Any]]
    segments: list[dict[str, Any]]
    is_stub: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "speakers": self.speakers,
            "segments": self.segments,
            "is_stub": self.is_stub,
        }

    @classmethod
    def passthrough(cls, transcript: str) -> "DiarizationResult":
        """Return a stub result that passes the transcript through as one speaker."""
        return cls(
            speakers=[{"id": "SPEAKER_00", "label": "Unknown"}],
            segments=[
                {
                    "speaker": "SPEAKER_00",
                    "start": 0.0,
                    "end": None,
                    "text": transcript,
                }
            ],
            is_stub=True,
        )


@dataclass(slots=True)
class DiarizationTask:
    ai_job_id: str
    transcript: str
    language_hint: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)
