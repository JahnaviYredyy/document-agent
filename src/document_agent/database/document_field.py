"""Database model for normalized extracted document fields and their embeddings."""

from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from document_agent.database.db_models import Base


class DocumentField(Base):
    """Stores one dynamically extracted field and its semantic embedding."""

    __tablename__ = "document_fields"

    __table_args__ = (
        UniqueConstraint(
            "document_id",
            "field_name",
            name="uq_document_fields_document_field",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(40),
        primary_key=True,
    )

    document_id: Mapped[str] = mapped_column(
        String(40),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    field_name: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        server_default="",
    )

    data_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="unknown",
    )

    value_json: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
    )

    value_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    page: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    evidence: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    embedding: Mapped[list[float]] = mapped_column(
        Vector(384),
        nullable=False,
    )
