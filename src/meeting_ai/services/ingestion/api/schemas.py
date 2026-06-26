from __future__ import annotations

from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

from meeting_ai.services.ingestion.application.commands import CreateJobCommand
from meeting_ai.services.ingestion.domain.security import validate_public_webhook_url
from meeting_ai.services.ingestion.domain.status import JobStatus


class AudioRefRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    bucket: str | None = Field(default=None, min_length=1)
    key: str | None = Field(default=None, min_length=1)
    presigned_url: HttpUrl | None = None

    @model_validator(mode="after")
    def validate_audio_ref(self) -> "AudioRefRequest":
        has_bucket_key = self.bucket is not None and self.key is not None
        has_presigned = self.presigned_url is not None

        if has_bucket_key == has_presigned:
            raise ValueError("audio_ref must provide bucket/key or presigned_url")

        return self

    def normalized(self) -> dict[str, str]:
        if self.presigned_url is not None:
            return {"presigned_url": str(self.presigned_url)}
        return {"bucket": str(self.bucket), "key": str(self.key)}


class ChunkManifestItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(min_length=1)
    index: int | None = Field(default=None, ge=0)


class CreateJobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    backend_job_id: str
    tenant_id: str
    audio_ref: AudioRefRequest
    language_hint: str | None = Field(default=None, max_length=64)
    chunk_manifest: list[ChunkManifestItem] | None = None
    webhook_url: HttpUrl
    webhook_secret: str = Field(min_length=8, max_length=2048)

    @field_validator("backend_job_id", "tenant_id")
    @classmethod
    def validate_uuid_string(cls, value: str) -> str:
        UUID(value)
        return value

    @field_validator("webhook_url")
    @classmethod
    def validate_webhook_target(cls, value: HttpUrl) -> HttpUrl:
        validate_public_webhook_url(str(value))
        return value

    @field_validator("language_hint")
    @classmethod
    def normalize_language_hint(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None

    def to_command(self) -> CreateJobCommand:
        manifest: list[dict[str, Any]] | None = None
        if self.chunk_manifest is not None:
            manifest = [item.model_dump(mode="python") for item in self.chunk_manifest]

        return CreateJobCommand(
            backend_job_id=self.backend_job_id,
            tenant_id=self.tenant_id,
            audio_ref=self.audio_ref.normalized(),
            language_hint=self.language_hint,
            chunk_manifest=manifest,
            webhook_url=str(self.webhook_url),
            webhook_secret=self.webhook_secret,
        )


class CreateJobResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ai_job_id: UUID
    status: JobStatus
