from uuid import UUID
from ngn_ai.contracts.dtos import CreateJobRequest, JobResponse, JobStatus
from ngn_ai.contracts.events import JobCreatedEvent
from ngn_ai.infra.event_bus import EventBus
from ..domain.models import IngestionJob
from ..ports.repository import JobRepository

class IngestionService:
    def __init__(self, repo: JobRepository, event_bus: EventBus):
        self.repo = repo
        self.event_bus = event_bus

    async def create_job(self, request: CreateJobRequest, file_path: str = None) -> JobResponse:
        job = IngestionJob(
            meeting_name=request.meeting_name,
            participant_count=request.participant_count,
            language=request.language,
            file_path=file_path,
            status=JobStatus.PENDING
        )
        
        created_job = await self.repo.create(job)
        
        # Emit event
        if file_path:
            await self.event_bus.publish(JobCreatedEvent(
                job_id=created_job.job_id,
                file_path=file_path,
                bucket="ngn-meetings" 
            ))

        return JobResponse(
            job_id=created_job.job_id,
            status=JobStatus(created_job.status),
            created_at=created_job.created_at,
            updated_at=created_job.updated_at,
            metadata={
                "meeting_name": created_job.meeting_name,
                "language": created_job.language
            }
        )
