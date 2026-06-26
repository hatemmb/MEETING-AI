from __future__ import annotations

from abc import ABC, abstractmethod


class StoragePort(ABC):
    """Saves pipeline outputs to any fsspec-compatible backend.

    Two outputs per job:
    - transcript: raw text from ASR
    - summary: structured JSON from NLP
    """

    @abstractmethod
    async def save_transcript(self, job_id: str, text: str) -> str:
        # Returns the storage key, e.g. "transcripts/abc123/transcript.txt"
        ...

    @abstractmethod
    async def save_summary(self, job_id: str, data: dict) -> str:
        # Returns the storage key, e.g. "summaries/abc123/summary.json"
        ...
