from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class CreateJobCommand:
    backend_job_id: str
    tenant_id: str
    audio_ref: dict[str, Any]
    webhook_url: str
    webhook_secret: str
    language_hint: str | None = None
    chunk_manifest: list[dict[str, Any]] | None = None
