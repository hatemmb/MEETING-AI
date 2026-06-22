from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class DiarizationQueueConsumerPort(ABC):
    @abstractmethod
    async def consume(self, timeout_seconds: int) -> dict[str, Any] | None:
        ...


class DiarizationQueuePublisherPort(ABC):
    @abstractmethod
    async def publish(self, event: dict[str, Any]) -> None:
        ...
