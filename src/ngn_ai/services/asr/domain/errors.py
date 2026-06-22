from __future__ import annotations


class ASRError(Exception):
    """Base error for the ASR service."""

    def __init__(self, ai_job_id: str, reason: str) -> None:
        self.ai_job_id = ai_job_id
        self.reason = reason
        super().__init__(f"ASR failed for job {ai_job_id}: {reason}")


class AudioDownloadError(ASRError):
    """Raised when the audio file cannot be fetched from storage."""


class TranscriptionAPIError(ASRError):
    """Raised when the OpenRouter transcription API returns an error."""
