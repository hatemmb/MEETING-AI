from __future__ import annotations

import json
from datetime import datetime, timezone

from redis.asyncio import Redis

from ..domain.job_state import JobState
from ..domain.status import JobStatus
from ..ports.job_state import JobStatePort


class RedisJobStateAdapter(JobStatePort):
    def __init__(self, redis: Redis[str], ttl_seconds: int):
        self.redis = redis
        self.ttl_seconds = ttl_seconds

    async def create(self, job: JobState) -> JobState:
        backend_key = self._backend_key(job.backend_job_id)
        created = await self.redis.set(backend_key, job.ai_job_id, ex=self.ttl_seconds, nx=True)

        if not created:
            existing_ai_job_id = await self.redis.get(backend_key)
            if existing_ai_job_id is None:
                return await self.create(job)

            existing_job = await self.get(str(existing_ai_job_id))
            if existing_job is not None:
                return existing_job

            await self.redis.delete(backend_key)
            return await self.create(job)

        payload = {
            "ai_job_id": job.ai_job_id,
            "backend_job_id": job.backend_job_id,
            "tenant_id": job.tenant_id,
            "status": job.status.value,
            "created_at": job.created_at.isoformat(),
            "updated_at": job.updated_at.isoformat(),
            "audio_ref": json.dumps(job.audio_ref),
            "retry_count": str(job.retry_count),
        }

        job_key = self._job_key(job.ai_job_id)
        await self.redis.hset(job_key, mapping=payload)  # type: ignore[arg-type]
        await self.redis.expire(job_key, self.ttl_seconds)
        return job

    async def update_status(self, ai_job_id: str, status: JobStatus) -> JobState | None:
        job_key = self._job_key(ai_job_id)
        now = datetime.now(timezone.utc).isoformat()

        exists = await self.redis.exists(job_key)
        if not exists:
            return None

        await self.redis.hset(job_key, mapping={"status": status.value, "updated_at": now})
        await self.redis.expire(job_key, self.ttl_seconds)
        return await self.get(ai_job_id)

    async def get(self, ai_job_id: str) -> JobState | None:
        data = await self.redis.hgetall(self._job_key(ai_job_id))
        if not data:
            return None

        return JobState(
            ai_job_id=str(data["ai_job_id"]),
            backend_job_id=str(data["backend_job_id"]),
            tenant_id=str(data["tenant_id"]),
            status=JobStatus(str(data["status"])),
            created_at=datetime.fromisoformat(str(data["created_at"])),
            updated_at=datetime.fromisoformat(str(data["updated_at"])),
            audio_ref=json.loads(str(data["audio_ref"])),
            retry_count=int(str(data["retry_count"])),
        )

    def _job_key(self, ai_job_id: str) -> str:
        return f"ingestion:job:{ai_job_id}"

    def _backend_key(self, backend_job_id: str) -> str:
        return f"ingestion:backend:{backend_job_id}"
