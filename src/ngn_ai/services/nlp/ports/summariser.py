from __future__ import annotations

from abc import ABC, abstractmethod

from ..domain.models import MeetingSummary, NLPTask


class SummariserPort(ABC):
    """Port: extract structured insights from a meeting transcript."""

    @abstractmethod
    async def summarise(self, task: NLPTask) -> MeetingSummary:
        ...
