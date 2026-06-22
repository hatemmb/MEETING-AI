from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
from typing import Any

import httpx
import structlog

from ..ports.callback import CallbackPort

logger = structlog.get_logger()


class HttpWebhookAdapter(CallbackPort):
    def __init__(
        self,
        *,
        timeout_seconds: float,
        max_retries: int,
        base_backoff_seconds: float = 0.5,
    ) -> None:
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.base_backoff_seconds = base_backoff_seconds

    async def send_event(self, webhook_url: str, secret: str, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        signature = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
        headers = {
            "content-type": "application/json",
            "X-Signature": signature,
        }

        for attempt in range(1, self.max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                    response = await client.post(webhook_url, content=body, headers=headers)

                if 200 <= response.status_code < 300:
                    return

                raise RuntimeError(f"webhook_http_status:{response.status_code}")
            except Exception as exc:
                if attempt == self.max_retries:
                    logger.error(
                        "webhook_delivery_failed",
                        event_type="webhook.failed",
                        webhook_url=webhook_url,
                        attempt=attempt,
                        error=str(exc),
                    )
                    raise

                delay = self.base_backoff_seconds * (2 ** (attempt - 1))
                logger.warning(
                    "webhook_retry_scheduled",
                    event_type="webhook.retry",
                    webhook_url=webhook_url,
                    attempt=attempt,
                    next_delay_seconds=delay,
                    error=str(exc),
                )
                await asyncio.sleep(delay)
