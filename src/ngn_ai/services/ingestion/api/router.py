from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, File, UploadFile
from ngn_ai.contracts.dtos import CreateJobRequest, JobResponse

from ..application.service import IngestionService

router = APIRouter(prefix="/jobs", tags=["Ingestion"])


@router.post("/", response_model=JobResponse)
@inject
async def create_job(
    request: CreateJobRequest, service: FromDishka[IngestionService]
) -> JobResponse:
    return await service.create_job(request)


@router.post("/upload", response_model=JobResponse)
@inject
async def upload_job(
    service: FromDishka[IngestionService],
    file: Annotated[UploadFile, File(...)],
    # request metadata passed as form or similar - simplifying for MVP
) -> JobResponse:
    # In a real app, we'd stream to S3 here.
    # For MVP, assuming file is 'uploaded' to object store manually or placeholder path
    fake_s3_path = f"s3://ngn-meetings/{file.filename}"

    req = CreateJobRequest(meeting_name=file.filename or "Uploaded Meeting")
    return await service.create_job(req, file_path=fake_s3_path)
