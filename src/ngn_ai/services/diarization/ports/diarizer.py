from __future__ import annotations

from abc import ABC, abstractmethod

from ..domain.models import DiarizationResult, DiarizationTask


class DiarizerPort(ABC):
    """Port: separate speakers in a transcript."""

    @abstractmethod
    async def diarize(self, task: DiarizationTask) -> DiarizationResult:
        ...
