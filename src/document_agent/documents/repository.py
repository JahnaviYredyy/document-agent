
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from document_agent.database.database import create_database_engine
from document_agent.database.db_models import DocumentModel
from document_agent.models import Document


class DocumentRepository:
    """Handles database operations for documents."""

    def __init__(self, session: Session | None = None):
       
        self.session = session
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
            owner_id=document.owner_id,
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

    def get_by_id(self, document_id: str,owner_id:str | None = None,):
        """Find a document using its ID."""
        statement = select(DocumentModel).where(
            DocumentModel.id == document_id
        )

        if owner_id is not None:
            statement = statement.where(
                DocumentModel.owner_id == owner_id
            )

        if self.session is not None:
            return self.session.scalar(statement)

        with self.SessionLocal() as session:
            return session.scalar(statement)
    
    def delete_by_id(self,document_id:str,owner_id:str | None = None)->bool:
        """Delete a document record using its id"""

        document = self.get_by_id(document_id,owner_id=owner_id,)

        if document is None:
            return False

        if self.session is not None:
            try:
                self.session.delete(document)
                self.session.commit()
                return True

            except Exception:
                self.session.rollback()
                raise

        with self.SessionLocal.begin() as session:
            database_document = session.get(
                DocumentModel,
                document_id,
            )

            if database_document is None:
                return False
                
            if(
                owner_id is not None
                and database_document.owner_id !=owner_id
            ):
                return False
            session.delete(database_document)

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

    def list_all(
        self,
        owner_id:str | None = None,
    ):
        """Retrieve all documents."""

        statement = select(DocumentModel)

        if owner_id is not None:
            statement = statement.where(
                DocumentModel.owner_id == owner_id
            )

        statement = statement.order_by(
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

    def preview_text(
        self,
        document_id: str,
        preview_text: str,
        owner_id: str,
    ) -> bool:
        """Update the saved preview text for a document"""
        document = self.get_by_id(
            document_id,
            owner_id = owner_id,
        )

        if document is None:
            return False

        document.preview_text = preview_text

        if self.session is not None:
            try:
                self.session.commit()
                return True 
            except Exception:
                self.session.rollback()
                raise
            
        with self.SessionLocal.begin() as session:
            database_document =  session.get(
                DocumentModel,
                document_id,
            )

            if(
                database_document is None
                or database_document.owner_id !=owner_id
            ):
                return False
            database_document.preview_text = preview_text

        return True