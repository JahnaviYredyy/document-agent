
# This file coordinates document ingestion and document intelligence.

import logging

from sqlalchemy.orm import Session

from document_agent.documents.document_processor import DocumentProcessor
from document_agent.documents.document_classifier import DocumentClassifier
from document_agent.documents.document_extractor import DocumentExtractor
from document_agent.documents.document_schemas import ExtractionResult
from document_agent.documents.repository import DocumentRepository
from document_agent.repositories.document_chunk_repository import (
    DocumentChunkRepository,
)


logger = logging.getLogger(__name__)


class DocumentIngestionService:
    """
    Coordinates document processing, chunk storage,
    document classification, and information extraction.
    """

    def __init__(self, db: Session):
        self.db = db

        self.document_processor = DocumentProcessor()
        self.chunk_repository = DocumentChunkRepository(db=db)

        self.document_classifier = DocumentClassifier()
        self.document_extractor = DocumentExtractor()

        self.document_repository = DocumentRepository(session=db)

    def process_document(
        self,
        document_id: str,
        owner_id: str,
        pages: list[dict],
    ) -> int:
        """
        Process document pages, store chunks and embeddings,
        and extract structured document information.
        """

        # 1. Determine whether OCR was used on any page.
        has_ocr = any(
            page.get("text_source") in ("ocr", "pdf+ocr")
            for page in pages
        )

        # 2. Generate chunks and embeddings.
        processed_chunks = self.document_processor.process_pages(
            pages=pages,
            document_id=document_id,
        )

        # 3. Save chunks.
        if processed_chunks:
            self.chunk_repository.add_chunks(processed_chunks)

        # 4. Combine page text for classification and extraction.
        page_texts = []

        for page in pages:
            page_text = page.get("text", "")

            if not page_text or not page_text.strip():
                continue

            page_number = page.get("page_number")

            if page_number is not None:
                page_texts.append(
                    f"\n[PAGE {page_number}]\n{page_text}"
                )
            else:
                page_texts.append(page_text)

        document_text = "\n\n".join(page_texts)

        # 5. Perform document intelligence.
        document_type = "unknown"
        extraction_status = "failed"
        extracted_details = None

        try:
            if not document_text.strip():
                raise ValueError(
                    "No readable text available for extraction."
                )

            # Classify the document.
            document_type = self.document_classifier.classify(
                document_text
            )

            # Dynamically extract information.
            extraction_data = self.document_extractor.extract(
                document_text=document_text,
                document_type=document_type,
            )

            # Validate extracted information.
            validated_result = ExtractionResult.model_validate(
                extraction_data
            )

            extracted_details = validated_result.model_dump()

            # Determine extraction completeness.
            if (
                validated_result.missing_expected_fields
                or not validated_result.fields
            ):
                extraction_status = "partially_completed"
            else:
                extraction_status = "completed"

        except Exception:
            logger.exception(
                "Document intelligence failed for document %s.",
                document_id,
            )

        # 6. Save intelligence results and OCR information.
        # A failure here must not undo successful chunk ingestion.
        try:
            updated = self.document_repository.update_document_intelligence(
                document_id=document_id,
                owner_id=owner_id,
                document_type=document_type,
                extraction_status=extraction_status,
                extracted_details=extracted_details,
                has_ocr=has_ocr,
            )

            if not updated:
                logger.warning(
                    "Could not save document intelligence: "
                    "document %s was not found for owner %s.",
                    document_id,
                    owner_id,
                )

        except Exception:
            logger.exception(
                "Could not save document intelligence for document %s. "
                "Document ingestion will continue.",
                document_id,
            )

        # 7. Return the number of stored chunks.
        return len(processed_chunks)
