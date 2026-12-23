"""add document processing progress columns

Revision ID: c3a9f1d2e4b8
Revises: b7e41c2a9d03
Create Date: 2026-12-23 14:22:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c3a9f1d2e4b8"
down_revision: Union[str, Sequence[str], None] = "b7e41c2a9d03"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "documents",
        sa.Column("processing_stage", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "documents",
        sa.Column("processing_progress", sa.Integer(), nullable=True),
    )
    op.add_column(
        "documents",
        sa.Column("processing_message", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("documents", "processing_message")
    op.drop_column("documents", "processing_progress")
    op.drop_column("documents", "processing_stage")
