from __future__ import annotations

import io
import json

from minio import Minio

from meeting_ai.settings import settings

from .ports import StoragePort


class MinioStorageAdapter(StoragePort):
    """Saves job outputs (transcript + summary) to MinIO / S3."""

    def __init__(self) -> None:
        endpoint = settings.S3_ENDPOINT_URL.replace("http://", "").replace("https://", "")
        self._client = Minio(
            endpoint,
            access_key=settings.S3_ACCESS_KEY,
            secret_key=settings.S3_SECRET_KEY,
            secure=settings.S3_ENDPOINT_URL.startswith("https"),
            region=settings.S3_REGION,
        )
        self._bucket = settings.S3_BUCKET_NAME
        # make sure bucket exists
        try:
            if not self._client.bucket_exists(self._bucket):
                self._client.make_bucket(self._bucket)
        except Exception:
            pass

    async def save_transcript(self, job_id: str, text: str) -> str:
        key = f"transcripts/{job_id}/transcript.txt"
        data = text.encode()
        self._client.put_object(self._bucket, key, io.BytesIO(data), len(data))
        return key

    async def save_summary(self, job_id: str, data: dict) -> str:
        key = f"summaries/{job_id}/summary.json"
        raw = json.dumps(data, indent=2).encode()
        self._client.put_object(self._bucket, key, io.BytesIO(raw), len(raw))
        return key
