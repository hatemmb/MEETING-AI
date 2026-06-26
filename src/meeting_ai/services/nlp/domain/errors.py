from __future__ import annotations


class NLPError(Exception):
    def __init__(self, ai_job_id: str, reason: str) -> None:
        self.ai_job_id = ai_job_id
        self.reason = reason
        super().__init__(f"NLP failed for job {ai_job_id}: {reason}")


class SummarisationAPIError(NLPError):
    """Raised when the summarisation API returns an error."""
