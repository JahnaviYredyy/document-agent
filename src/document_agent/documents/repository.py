
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from document_agent.database.database import SessionLocal
from document_agent.database.db_models import DocumentModel
from document_agent.models import Document


class DocumentRepository:
    """Handles database operations for documents."""

    def __init__(self, session: Session | None = None):
        self.session = session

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
            imported_at=datetime.fromisoformat(document.imported_at),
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
            with SessionLocal.begin() as session:
                session.add(database_document)

    def get_by_id(self, document_id: str, owner_id: str):
        """Retrieve a document belonging to the given user."""

        statement = select(DocumentModel).where(
            DocumentModel.id == document_id,
            DocumentModel.owner_id == owner_id,
        )

        if self.session is not None:
            return self.session.scalar(statement)

        with SessionLocal() as session:
            return session.scalar(statement)

    def delete_by_id(self, document_id: str, owner_id: str) -> bool:
        """Delete a document belonging to the given user."""

        if self.session is not None:
            try:
                statement = select(DocumentModel).where(
                    DocumentModel.id == document_id,
                    DocumentModel.owner_id == owner_id,
                )

                document = self.session.scalar(statement)

                if document is None:
                    return False

                self.session.delete(document)
                self.session.commit()
                return True

            except Exception:
                self.session.rollback()
                raise

        with SessionLocal.begin() as session:
            statement = select(DocumentModel).where(
                DocumentModel.id == document_id,
                DocumentModel.owner_id == owner_id,
            )

            document = session.scalar(statement)

            if document is None:
                return False

            session.delete(document)

        return True

    def get_by_sha256(self, file_hash: str, owner_id: str):
        """Find a document using its SHA-256 hash."""

        statement = select(DocumentModel).where(
            DocumentModel.sha256 == file_hash,
            DocumentModel.owner_id == owner_id,
        )

        if self.session is not None:
            return self.session.scalar(statement)

        with SessionLocal() as session:
            return session.scalar(statement)

    def list_all(self, owner_id: str):
        """Retrieve documents belonging to the given user."""

        statement = (
            select(DocumentModel)
            .where(DocumentModel.owner_id == owner_id)
            .order_by(DocumentModel.imported_at.desc())
        )

        if self.session is not None:
            return list(self.session.scalars(statement).all())

        with SessionLocal() as session:
            return list(session.scalars(statement).all())

    def preview_text(
        self,
        document_id: str,
        preview_text: str,
        owner_id: str,
    ) -> bool:
        """Update preview text for the given user's document."""

        if self.session is not None:
            try:
                statement = select(DocumentModel).where(
                    DocumentModel.id == document_id,
                    DocumentModel.owner_id == owner_id,
                )

                document = self.session.scalar(statement)

                if document is None:
                    return False

                document.preview_text = preview_text
                self.session.commit()
                return True

            except Exception:
                self.session.rollback()
                raise

        with SessionLocal.begin() as session:
            statement = select(DocumentModel).where(
                DocumentModel.id == document_id,
                DocumentModel.owner_id == owner_id,
            )

            document = session.scalar(statement)

            if document is None:
                return False

            document.preview_text = preview_text

        return True

    def update_processing_result(
        self,
        document_id: str,
        owner_id: str,
        status: str,
        page_count: int | None,
        preview_text: str | None,
        ocr_engine: str | None = None,
        ocr_confidence: str | None = None,
        show_ocr_confidence: bool = True,
    ) -> bool:
        """Save the result of background document processing."""

        if status not in {"completed", "failed"}:
            raise ValueError("Invalid processing status.")

        if self.session is not None:
            try:
                statement = select(DocumentModel).where(
                    DocumentModel.id == document_id,
                    DocumentModel.owner_id == owner_id,
                )

                document = self.session.scalar(statement)

                if document is None:
                    return False

                document.status = status
                document.page_count = page_count
                document.preview_text = preview_text

                if status == "completed":
                    document.ocr_engine = ocr_engine
                    document.ocr_confidence = ocr_confidence
                    document.show_ocr_confidence = True

                self.session.commit()
                return True

            except Exception:
                self.session.rollback()
                raise

        with SessionLocal.begin() as session:
            statement = select(DocumentModel).where(
                DocumentModel.id == document_id,
                DocumentModel.owner_id == owner_id,
            )

            document = session.scalar(statement)

            if document is None:
                return False

            document.status = status
            document.page_count = page_count
            document.preview_text = preview_text

            if status == "completed":
                document.ocr_engine = ocr_engine
                document.ocr_confidence = ocr_confidence
                document.show_ocr_confidence = True

            else:
                document.ocr_engine = None
                document.ocr_confidence = None
                document.show_ocr_confidence = None


        return True

    def update_document_intelligence(
        self,
        document_id: str,
        owner_id: str,
        document_type: str,
        extracted_details: dict[str, Any] | None,
        has_ocr: bool = False,
    ) -> bool:
        """
        Save document classification, extracted details,
        and OCR information.

        Only updates a document belonging to the specified user.
        """

        if not isinstance(has_ocr, bool):
            raise ValueError("has_ocr must be a boolean.")

        if self.session is not None:
            try:
                statement = select(DocumentModel).where(
                    DocumentModel.id == document_id,
                    DocumentModel.owner_id == owner_id,
                )

                document = self.session.scalar(statement)

                if document is None:
                    return False

                document.document_type = document_type
                document.extracted_details = extracted_details
                document.has_ocr = has_ocr

                self.session.commit()
                return True

            except Exception:
                self.session.rollback()
                raise

        with SessionLocal.begin() as session:
            statement = select(DocumentModel).where(
                DocumentModel.id == document_id,
                DocumentModel.owner_id == owner_id,
            )

            document = session.scalar(statement)

            if document is None:
                return False

            document.document_type = document_type
            document.extracted_details = extracted_details
            document.has_ocr = has_ocr

        return True
