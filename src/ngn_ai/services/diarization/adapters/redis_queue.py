from __future__ import annotations

import json
from typing import Any

from redis.asyncio import Redis

from ..ports.queue import (
    DiarizationQueueConsumerPort,
    DiarizationQueuePublisherPort,
)


class RedisDiarizationQueue(DiarizationQueueConsumerPort, DiarizationQueuePublisherPort):
    def __init__(self, redis: Redis[str], queue_key: str) -> None:
        self.redis = redis
        self.queue_key = queue_key

    async def publish(self, event: dict[str, Any]) -> None:
        await self.redis.rpush(self.queue_key, json.dumps(event))

    async def consume(self, timeout_seconds: int) -> dict[str, Any] | None:
        result = await self.redis.blpop(self.queue_key, timeout=timeout_seconds)
        if result is None:
            return None
        _key, payload = result
        return dict(json.loads(payload))
