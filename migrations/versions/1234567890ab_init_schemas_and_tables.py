"""Create PostgreSQL schemas for future service isolation.

Revision ID: 1234567890ab
Revises:
Create Date: 2024-02-07 10:00:00.000000

Note: The MVP stores all job state in Redis. These schemas are reserved for
future PostgreSQL-backed persistence (see ARCHITECTURE.md § Future Work).
Running ``alembic upgrade head`` is safe and idempotent.
"""

from typing import Sequence, Union

from alembic import op

revision: str = "1234567890ab"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS ingestion")
    op.execute("CREATE SCHEMA IF NOT EXISTS orchestrator")


def downgrade() -> None:
    op.execute("DROP SCHEMA IF EXISTS orchestrator")
    op.execute("DROP SCHEMA IF EXISTS ingestion")
