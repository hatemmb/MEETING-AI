from __future__ import annotations

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status

from meeting_ai.services.ingestion.api.schemas import CreateJobRequest, CreateJobResponse
from meeting_ai.services.ingestion.application.service import IngestionService
from meeting_ai.services.ingestion.domain.errors import QueuePublishError

router = APIRouter(prefix="/jobs", tags=["ingestion"])


async def get_ingestion_service(request: Request) -> IngestionService:
    service = getattr(request.app.state, "ingestion_service", None)
    if service is None:
        raise HTTPException(status_code=503, detail="ingestion_service_unavailable")
    return cast(IngestionService, service)


@router.post("", response_model=CreateJobResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_job(
    payload: CreateJobRequest,
    service: Annotated[IngestionService, Depends(get_ingestion_service)],
) -> CreateJobResponse:
    try:
        created = await service.create_job(payload.to_command())
    except QueuePublishError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "queue_publish_failed",
                "ai_job_id": exc.ai_job_id,
            },
        ) from exc

    return CreateJobResponse(ai_job_id=UUID(created.ai_job_id), status=created.status)
