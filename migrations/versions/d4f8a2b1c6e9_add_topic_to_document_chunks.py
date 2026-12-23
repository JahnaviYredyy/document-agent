"""add topic column to document_chunks

Revision ID: d4f8a2b1c6e9
Revises: c3a9f1d2e4b8
Create Date: 2026-12-23 16:22:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d4f8a2b1c6e9"
down_revision: Union[str, Sequence[str], None] = "c3a9f1d2e4b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "document_chunks",
        sa.Column("topic", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("document_chunks", "topic")
