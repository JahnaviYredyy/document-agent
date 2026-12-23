#This file handles database operations for document chunks
from uuid import uuid4 
from sqlalchemy.orm import Session
from sqlalchemy import select, delete 
from document_agent.database.document_chunk import DocumentChunk

class DocumentChunkRepository:
    """Handles database operations for document chunks and their embeddings"""

    def __init__(self,db:Session):
        self.db = db

    def add_chunks(self,chunks: list[dict])->list[DocumentChunk]:
        """Saves multiple document chunks and their embeddings"""

        if not chunks:
            return[]
        db_chunks = []
        for chunk in chunks:
            db_chunk = DocumentChunk(
                id = str(uuid4()),
                document_id = chunk["document_id"],
                page_number = chunk["page_number"],
                chunk_index = chunk["chunk_index"],
                text = chunk["text"],
                topic = chunk.get("topic"),
                embedding = chunk["embedding"]
            )

            db_chunks.append(db_chunk)
        
        try:
            self.db.add_all(db_chunks)
            self.db.commit()

            for chunk in db_chunks:
                self.db.refresh(chunk)
            return db_chunks

        except Exception:
            self.db.rollback()
            raise
        
    def get_by_document_id(
        self,
        document_id: str
    ) -> list[DocumentChunk]:
        """Retrieve all chunks belonging to a document"""
        statement=(
            select(DocumentChunk)
            .where(DocumentChunk.document_id == document_id)
            .order_by(
                DocumentChunk.page_number,
                DocumentChunk.chunk_index
            )
        )

        return list(self.db.scalars(statement).all())

    def delete_by_document_id(
        self,document_id:str
    ) -> int:
        """Delete all chunks belonging to a doc"""

        try:
            statement = delete(DocumentChunk).where(
                DocumentChunk.document_id == document_id
            )

            result = self.db.execute(statement)
            self.db.commit()

            return result.rowcount or 0

        except Exception:
            self.db.rollback()
            raise
     
      