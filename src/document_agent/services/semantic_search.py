
# This file finds document chunks semantically similar

from sqlalchemy import select
from sqlalchemy.orm import Session

from document_agent.documents.embedding_generator import EmbeddingGenerator
from document_agent.database.document_chunk import DocumentChunk
from document_agent.database.db_models import DocumentModel


class SemanticSearch:
    """Find semantically similar chunks belonging to a specific user."""

    def __init__(self, db: Session):
        self.db = db
        self.embedding_generator = EmbeddingGenerator()

    def search(
        self,
        question: str,
        limit: int = 5,
        document_id: str | None = None,
        owner_id: str | None = None,
    ) -> list[dict]:

        if not question or not question.strip():
            raise ValueError("Question cannot be empty.")

        if limit < 1:
            raise ValueError("Limit must be greater than zero.")

        if not owner_id:
            raise ValueError("Owner ID is required for semantic search.")

        # Generate embedding for the question.
        question_embedding = (
            self.embedding_generator.generate_embedding(question)
        )

        # Calculate cosine distance.
        distance = DocumentChunk.embedding.cosine_distance(
            question_embedding
        )

        # Join document chunks with their parent documents.
        statement = (
            select(DocumentChunk, distance.label("distance"))
            .join(
                DocumentModel,
                DocumentChunk.document_id == DocumentModel.id,
            )
            .where(DocumentModel.owner_id == owner_id)
        )

        # Optionally restrict search to one document.
        if document_id:
            statement = statement.where(
                DocumentChunk.document_id == document_id
            )

        statement = (
            statement
            .order_by(distance)
            .limit(limit)
        )

        results = self.db.execute(statement).all()

        return [
            {
                "document_id": chunk.document_id,
                "page_number": chunk.page_number,
                "chunk_index": chunk.chunk_index,
                "text": chunk.text,
                "distance": float(distance_value),
            }
            for chunk, distance_value in results
        ]
