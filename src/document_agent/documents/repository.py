
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from document_agent.database.database import create_database_engine
from document_agent.database.db_models import DocumentModel
from document_agent.models import Document


class DocumentRepository:
    """Handles database operations for documents."""

    def __init__(self, session: Session | None = None):
        # If a session is provided, use it.
        # FastAPI will provide one session per request.
        self.session = session

        # The CLI does not provide a session.
        # Therefore, create and manage one internally.
        self.engine = None
        self.SessionLocal = None

        if self.session is None:
            self.engine = create_database_engine()

            self.SessionLocal = sessionmaker(
                bind=self.engine,
                expire_on_commit=False,
            )

    def add(self, document: Document) -> None:
        """Insert a document into the database."""

        database_document = DocumentModel(
            id=document.id,
            original_name=document.original_name,
            file_type=document.file_type,
            sha256=document.sha256,
            size_bytes=document.size_bytes,
            stored_path=document.stored_path,
            status=document.status,
            imported_at=datetime.fromisoformat(
                document.imported_at
            ),
            page_count=document.page_count,
        )

        if self.session is not None:
            try:
                self.session.add(database_document)
                self.session.commit()
            except Exception:
                self.session.rollback()
                raise
        else:
            with self.SessionLocal.begin() as session:
                session.add(database_document)

    def get_by_id(self, document_id: str):
        """Find a document using its ID."""

        if self.session is not None:
            return self.session.get(
                DocumentModel,
                document_id,
            )

        with self.SessionLocal() as session:
            return session.get(
                DocumentModel,
                document_id,
            )
    
    def delete_by_id(self,document_id:str)->bool:
        """Delete a document record using its id"""
        if self.session is not None:
            try:
                document=self.session.get(
                    DocumentModel,
                    document_id,
                )
                if document is None:
                    return False
                self.session.delete(document)
                self.session.commit()
                return True

            except Exception:
                self.session,rollback()
                raise
        
        with self.sessionLocal.begin() as session:
            document=session.get(
                DocumentModel,
                document_id,
            )
            if document is None:
                return False
            session.delete(document)
        return True

    def get_by_sha256(self, file_hash: str):
        """Find a document using its SHA-256 hash."""

        statement = select(DocumentModel).where(
            DocumentModel.sha256 == file_hash
        )

        if self.session is not None:
            return self.session.scalar(statement)

        with self.SessionLocal() as session:
            return session.scalar(statement)

    def list_all(self):
        """Retrieve all documents."""

        statement = select(DocumentModel).order_by(
            DocumentModel.imported_at.desc()
        )

        if self.session is not None:
            return list(
                self.session.scalars(statement).all()
            )

        with self.SessionLocal() as session:
            return list(
                session.scalars(statement).all()
            )

    def close(self) -> None:
        """Close the repository's database engine if it owns one."""

        if self.engine is not None:
            self.engine.dispose()
