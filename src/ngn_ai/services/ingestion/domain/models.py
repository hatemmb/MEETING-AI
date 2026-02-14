from datetime import datetime
from uuid import uuid4

from sqlalchemy import Column, DateTime, Integer, String
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import DeclarativeBase


# Separate Base for Ingestion Schema
class Base(DeclarativeBase):
    pass


class IngestionJob(Base):
    __tablename__ = "ingestion_jobs"
    __table_args__ = {"schema": "ingestion"}

    job_id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    meeting_name = Column(String, nullable=False)
    status = Column(String, default="PENDING")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Metadata
    language = Column(String, default="en-US")
    participant_count = Column(Integer, nullable=True)
    file_path = Column(String, nullable=True)  # S3 path
