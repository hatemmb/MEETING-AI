from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class CallbackPort(ABC):
    @abstractmethod
    async def send_event(self, webhook_url: str, secret: str, payload: dict[str, Any]) -> None:
        ...
