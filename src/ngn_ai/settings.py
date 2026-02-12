
from typing import List, Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_ignore_empty=True, extra="ignore"
    )

    ENV: Literal["dev", "test", "prod"] = "dev"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str
    
    S3_ENDPOINT_URL: str
    S3_ACCESS_KEY: str
    S3_SECRET_KEY: str
    S3_BUCKET_NAME: str = "ngn-meetings"
    S3_REGION: str = "us-east-1"

    REDIS_URL: str = "redis://localhost:6379/0"

    SECRET_KEY: str
    CORS_ORIGINS: List[str] = ["*"]

    @property
    def is_dev(self) -> bool:
        return self.ENV == "dev"

settings = AppSettings()
