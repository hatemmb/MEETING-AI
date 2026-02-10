import pytest
from uuid import uuid4
from unittest.mock import AsyncMock, MagicMock
from ngn_ai.services.ingestion.application.service import IngestionService
from ngn_ai.contracts.dtos import CreateJobRequest, JobStatus
from ngn_ai.services.ingestion.domain.models import IngestionJob

@pytest.mark.asyncio
async def test_create_job():
    # Arrange
    repo_mock = AsyncMock()
    # Mocking repo.create to return a job with ID
    async def create_side_effect(job):
        job.job_id = uuid4()
        return job
    repo_mock.create.side_effect = create_side_effect

    event_bus_mock = AsyncMock()
    service = IngestionService(repo_mock, event_bus_mock)
    
    request = CreateJobRequest(meeting_name="Test Meeting")
    
    # Act
    response = await service.create_job(request, file_path="s3://bucket/file.mp3")
    
    # Assert
    assert response.metadata["meeting_name"] == "Test Meeting"
    assert response.status == JobStatus.PENDING
    event_bus_mock.publish.assert_called_once()
    repo_mock.create.assert_called_once()
