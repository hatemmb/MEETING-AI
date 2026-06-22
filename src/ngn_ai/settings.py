from __future__ import annotations

import sys
from typing import List, Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

    ENV: Literal["dev", "test", "prod"] = "dev"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = "postgresql+asyncpg://ngn:ngn_secret@localhost:5432/ngn_db"

    # Object storage (MinIO / S3-compatible)
    S3_ENDPOINT_URL: str = "http://localhost:9000"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_BUCKET_NAME: str = "ngn-meetings"
    S3_REGION: str = "us-east-1"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    JOB_TTL: int = 86400

    # Queue keys for each pipeline stage
    INGESTION_QUEUE_KEY: str = "ingestion:queue:jobs"
    ASR_QUEUE_KEY: str = "asr:queue:jobs"
    DIARIZATION_QUEUE_KEY: str = "diarization:queue:jobs"
    NLP_QUEUE_KEY: str = "nlp:queue:jobs"
    ORCHESTRATOR_QUEUE_KEY: str = "orchestrator:queue:jobs"

    # Webhook delivery
    WEBHOOK_TIMEOUT: float = 5.0
    WEBHOOK_MAX_RETRIES: int = 4

    # Worker
    WORKER_POLL_TIMEOUT: int = 5

    # Service identity
    SERVICE_NAME: str = "ngn-ai"

    # Security — must be set explicitly in production; no insecure default
    SECRET_KEY: str = ""

    # CORS — restrict to localhost by default; override in production
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:8000"]

    # External AI APIs
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_ASR_MODEL: str = "qwen/qwen3-asr-flash-2026-02-10"

    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_NLP_MODEL: str = "claude-sonnet-4-6"

    @property
    def is_dev(self) -> bool:
        return self.ENV == "dev"

    @property
    def is_test(self) -> bool:
        return self.ENV == "test"

    def validate_production_secrets(self) -> None:
        """Fail fast in production if required secrets are missing."""
        if self.ENV == "prod":
            missing = []
            if not self.SECRET_KEY:
                missing.append("SECRET_KEY")
            if not self.OPENROUTER_API_KEY:
                missing.append("OPENROUTER_API_KEY")
            if not self.ANTHROPIC_API_KEY:
                missing.append("ANTHROPIC_API_KEY")
            if missing:
                print(
                    f"FATAL: required environment variables not set: {', '.join(missing)}",
                    file=sys.stderr,
                )
                sys.exit(1)


settings = AppSettings()
