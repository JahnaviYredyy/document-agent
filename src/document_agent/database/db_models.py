
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Integer,
    String,
    Text,
    ForeignKey,
    UniqueConstraint,
    func,
    JSON,
    Float
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for all declarative models."""
    pass


class UserModel(Base):
    """Represents a registered application user."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(
        String(40),
        primary_key=True,
    )

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
    )

    hashed_password: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class DocumentModel(Base):
    """Represents a document in the PostgreSQL database."""

    __tablename__ = "documents"

    __table_args__ = (
        UniqueConstraint(
            "owner_id",
            "sha256",
            name="uq_documents_owner_sha256",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(40),
        primary_key=True,
    )

    original_name: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    file_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    size_bytes: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    stored_path: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    imported_at: Mapped[object] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    page_count: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    owner_id: Mapped[str | None] = mapped_column(
        String(40),
        ForeignKey("users.id"),
        nullable=True,
    )

    preview_text: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    document_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        server_default="unknown",
    )

    extracted_details: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True,
    )

    has_ocr: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="false",
    )

    ocr_engine: Mapped[str | None] = mapped_column(
    String(50),
    nullable=True,
    )

    ocr_confidence: Mapped[float | None] = mapped_column(
    Float,
    nullable=True,
    )

    show_ocr_confidence: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="true",
    )

    processing_stage: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    processing_progress: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    processing_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
