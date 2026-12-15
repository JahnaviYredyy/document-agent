#This file coordinates the complete document ingestion process and save chunks
from sqlalchemy.orm import Session

from document_agent.documents.document_processor import DocumentProcessor
from document_agent.repositories.document_chunk_repository import (
    DocumentChunkRepository
)


class DocumentIngestionService:
    """
    Coordinates document processing and database storage.
    """

    def __init__(self, db: Session):
        self.db = db

        self.document_processor = DocumentProcessor()

        self.chunk_repository = DocumentChunkRepository(
            db=db
        )

    def process_document(
        self,
        document_id: str,
        pages: list[dict]
    ) -> int:
        """
        Process document pages, generate embeddings,
        and store the resulting chunks.
        """

        # Clean text, create chunks, and generate embeddings.
        processed_chunks = self.document_processor.process_pages(
            pages=pages,
            document_id=document_id
        )

        # Store chunks and embeddings.
        if not processed_chunks:
            return 0

        self.chunk_repository.add_chunks(processed_chunks)

        # Return the number of stored chunks.
        return len(processed_chunks)
