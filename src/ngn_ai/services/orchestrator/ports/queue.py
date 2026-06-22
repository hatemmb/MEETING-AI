from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class OrchestratorQueueConsumerPort(ABC):
    @abstractmethod
    async def consume(self, timeout_seconds: int) -> dict[str, Any] | None:
        ...
