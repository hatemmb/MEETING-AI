from __future__ import annotations


class DiarizationError(Exception):
    def __init__(self, ai_job_id: str, reason: str) -> None:
        self.ai_job_id = ai_job_id
        self.reason = reason
        super().__init__(f"Diarization failed for job {ai_job_id}: {reason}")
