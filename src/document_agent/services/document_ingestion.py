
# This file coordinates document ingestion and document intelligence.

import logging
from typing import Callable

from sqlalchemy.orm import Session

from document_agent.documents.document_processor import DocumentProcessor
from document_agent.documents.document_classifier import DocumentClassifier
from document_agent.documents.document_extractor import DocumentExtractor
from document_agent.documents.document_schemas import ExtractionResult
from document_agent.documents.embedding_generator import get_embedding_generator
from document_agent.documents.repository import DocumentRepository
from document_agent.repositories.document_chunk_repository import (
    DocumentChunkRepository,
)
from document_agent.repositories.document_field_repository import (
    DocumentFieldRepository,
    build_field_embedding_text,
    format_field_value_text,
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
        self.field_repository = DocumentFieldRepository(db=db)
        self.embedding_generator = get_embedding_generator()

        self.document_classifier = DocumentClassifier()
        self.document_extractor = DocumentExtractor()

        self.document_repository = DocumentRepository(session=db)

    def index_extracted_fields(
        self,
        document_id: str,
        extracted_details: dict | None,
    ) -> int:
        """Embed and persist normalized extracted fields for semantic search."""
        fields = (extracted_details or {}).get("fields") or {}
        if not fields:
            self.field_repository.replace_for_document(document_id, [])
            return 0

        records = []
        embedding_texts = []

        for field_name, field_data in fields.items():
            if not isinstance(field_data, dict):
                continue

            value = field_data.get("value")
            description = field_data.get("description") or ""
            data_type = field_data.get("data_type") or "unknown"
            page = field_data.get("page")
            evidence = field_data.get("evidence")
            value_text = format_field_value_text(value)

            embed_text = build_field_embedding_text(
                field_name=field_name,
                description=description,
                value_text=value_text,
                evidence=evidence,
            )
            if not embed_text:
                continue

            records.append({
                "field_name": field_name,
                "description": description,
                "data_type": data_type,
                "value_json": value,
                "value_text": value_text,
                "page": page,
                "evidence": evidence,
            })
            embedding_texts.append(embed_text)

        if not records:
            self.field_repository.replace_for_document(document_id, [])
            return 0

        embeddings = self.embedding_generator.generate_embeddings(
            embedding_texts
        )
        for record, embedding in zip(records, embeddings):
            record["embedding"] = embedding

        self.field_repository.replace_for_document(document_id, records)
        return len(records)

    def process_document(
        self,
        document_id: str,
        owner_id: str,
        pages: list[dict],
        progress_callback: Callable[[str, int, str], None] | None = None,
    ) -> int:
        """
        Process document pages, store chunks and embeddings,
        and extract structured document information.
        """

        def _report(stage: str, progress: int, message: str) -> None:
            if progress_callback is None:
                return
            try:
                progress_callback(stage, progress, message)
            except Exception:
                logger.debug("Progress callback failed for %s.", document_id)

        # 1. Determine whether OCR was used on any page.
        has_ocr = any(
            page.get("text_source") in ("ocr", "pdf+ocr")
            for page in pages
        )

        # 2. Generate chunks and embeddings.
        _report("chunking", 45, "Chunking and embedding text...")
        processed_chunks = self.document_processor.process_pages(
            pages=pages,
            document_id=document_id,
        )

        # 3. Replace chunks (supports both fresh uploads and reprocessing).
        self.chunk_repository.delete_by_document_id(document_id)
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
        extracted_details = None

        try:
            if not document_text.strip():
                raise ValueError(
                    "No readable text available for extraction."
                )

            # Classify the document.
            _report("classifying", 70, "Classifying document type...")
            document_type = self.document_classifier.classify(
                document_text
            )

            # Dynamically extract information.
            _report("extracting_fields", 82, "Extracting structured fields...")
            extraction_data = self.document_extractor.extract(
                document_text=document_text,
                document_type=document_type,
            )

            # Validate extracted information.
            validated_result = ExtractionResult.model_validate(
                extraction_data
            )

            extracted_details = validated_result.model_dump()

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
            else:
                _report("indexing_fields", 92, "Indexing extracted fields...")
                indexed_count = self.index_extracted_fields(
                    document_id=document_id,
                    extracted_details=extracted_details,
                )
                logger.info(
                    "Indexed %s normalized document_fields rows for document %s.",
                    indexed_count,
                    document_id,
                )

        except Exception:
            logger.exception(
                "Could not save document intelligence for document %s. "
                "Document ingestion will continue.",
                document_id,
            )

        # 7. Return the number of stored chunks.
        return len(processed_chunks)
