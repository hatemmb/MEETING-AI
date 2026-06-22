from __future__ import annotations

from abc import ABC, abstractmethod

from ..domain.models import AudioRef, TranscriptionResult


class TranscriberPort(ABC):
    """Port: transcribe raw audio bytes into text."""

    @abstractmethod
    async def transcribe(
        self,
        audio_ref: AudioRef,
        *,
        language_hint: str | None = None,
    ) -> TranscriptionResult:
        ...
