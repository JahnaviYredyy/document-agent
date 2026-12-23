#This file defines the database structure for document chunks
from sqlalchemy import String, Text, Integer, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from pgvector.sqlalchemy import Vector
from document_agent.database.db_models import Base 

class DocumentChunk(Base):
    """Stores document text chunks and their embeddings"""
    __tablename__= "document_chunks"

    id:Mapped[str] = mapped_column(
        String(40),
        primary_key = True
    )
    document_id:Mapped[str] = mapped_column(
        String(40),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable = False,
        index = True
    )

    page_number: Mapped[int] = mapped_column(
        Integer,
        nullable = False
    )

    chunk_index: Mapped[int] = mapped_column(
        Integer,
        nullable = False
    )

    text: Mapped[str] = mapped_column(
        Text,
        nullable = False
    )

    topic: Mapped[str | None] = mapped_column(
        Text,
        nullable = True
    )

    embedding: Mapped[list[float]] = mapped_column(
        Vector(384),
        nullable = False
    )