from datetime import datetime

from sqlalchemy import Column, DateTime, String
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class JobState(Base):
    __tablename__ = "job_states"
    __table_args__ = {"schema": "orchestrator"}

    job_id = Column(PG_UUID(as_uuid=True), primary_key=True)
    status = Column(String, nullable=False)
    current_step = Column(String, nullable=True)
    last_updated = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    error_message = Column(String, nullable=True)
