from __future__ import annotations

import asyncio
import json

import fsspec
import structlog

from .ports import StoragePort

logger = structlog.get_logger()


class FsspecStorageAdapter(StoragePort):
    """Writes job outputs to any fsspec-compatible backend.

    The backend is determined by the URL scheme in base_url:
    - file:///path/to/dir   → local filesystem
    - s3://bucket/prefix    → S3 or S3-compatible (MinIO, R2, ...)
    - gcs://bucket/prefix   → Google Cloud Storage

    For non-AWS S3 targets set AWS_ENDPOINT_URL, AWS_ACCESS_KEY_ID,
    and AWS_SECRET_ACCESS_KEY in the environment — s3fs picks them up
    automatically.
    """

    def __init__(self, base_url: str) -> None:
        self._base = base_url.rstrip("/")

    async def save_transcript(self, job_id: str, text: str) -> str:
        path = f"{self._base}/transcripts/{job_id}/transcript.txt"
        await asyncio.to_thread(self._write, path, text)
        logger.info("transcript_saved", path=path, job_id=job_id)
        return path

    async def save_summary(self, job_id: str, data: dict) -> str:
        path = f"{self._base}/summaries/{job_id}/summary.json"
        await asyncio.to_thread(self._write, path, json.dumps(data, indent=2))
        logger.info("summary_saved", path=path, job_id=job_id)
        return path

    def _write(self, path: str, content: str) -> None:
        fs, fpath = fsspec.url_to_fs(path)
        parent = fpath.rsplit("/", 1)[0]
        fs.makedirs(parent, exist_ok=True)
        with fs.open(fpath, "w") as f:
            f.write(content)
