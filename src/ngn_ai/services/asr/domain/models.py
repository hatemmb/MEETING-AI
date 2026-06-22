from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True, frozen=True)
class AudioRef:
    """Resolved reference to audio content.

    Created from the raw ``audio_ref`` dict in the pipeline event envelope.
    Exactly one of ``presigned_url`` or ``(bucket, key)`` is set.
    """

    presigned_url: str | None
    bucket: str | None
    key: str | None

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "AudioRef":
        return cls(
            presigned_url=d.get("presigned_url"),
            bucket=d.get("bucket"),
            key=d.get("key"),
        )

    @property
    def is_presigned(self) -> bool:
        return self.presigned_url is not None


@dataclass(slots=True, frozen=True)
class TranscriptionResult:
    """Successful output from the ASR stage."""

    transcript: str
    language_detected: str | None = None
