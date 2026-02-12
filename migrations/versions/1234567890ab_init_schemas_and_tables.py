"""init_schemas_and_tables

Revision ID: 1234567890ab
Revises: 
Create Date: 2024-02-07 10:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '1234567890ab'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create schemas
    op.execute("CREATE SCHEMA IF NOT EXISTS ingestion")
    op.execute("CREATE SCHEMA IF NOT EXISTS orchestrator")
    
    # Ingestion Jobs
    op.create_table('ingestion_jobs',
        sa.Column('job_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('meeting_name', sa.String(), nullable=False),
        sa.Column('status', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.Column('language', sa.String(), nullable=True),
        sa.Column('participant_count', sa.Integer(), nullable=True),
        sa.Column('file_path', sa.String(), nullable=True),
        sa.PrimaryKeyConstraint('job_id'),
        schema='ingestion'
    )
    
    # Orchestrator Job States
    op.create_table('job_states',
        sa.Column('job_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('status', sa.String(), nullable=False),
        sa.Column('current_step', sa.String(), nullable=True),
        sa.Column('last_updated', sa.DateTime(), nullable=True),
        sa.Column('error_message', sa.String(), nullable=True),
        sa.PrimaryKeyConstraint('job_id'),
        schema='orchestrator'
    )


def downgrade() -> None:
    op.drop_table('job_states', schema='orchestrator')
    op.drop_table('ingestion_jobs', schema='ingestion')
    op.execute("DROP SCHEMA IF EXISTS orchestrator")
    op.execute("DROP SCHEMA IF EXISTS ingestion")
