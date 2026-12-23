
import logging
from pathlib import Path

from document_agent.database.database import SessionLocal
from document_agent.repositories.document_chunk_repository import (
    DocumentChunkRepository,
)
from document_agent.repositories.document_field_repository import (
    DocumentFieldRepository,
)
from document_agent.documents.repository import DocumentRepository
from document_agent.documents.importer import DocumentImporter
from document_agent.documents.storage import DocumentStorage
from document_agent.documents.csv_reader import CSVReader
from document_agent.documents.pdf_reader import PDFReader
from document_agent.services.document_ingestion import (
    DocumentIngestionService,
)


logger = logging.getLogger(__name__)

# Preview configuration
MAX_PREVIEW_CHARS = 2000
MAX_CSV_ROWS = 5
MAX_CSV_COLUMNS = 5


def generate_preview_text(
    file_type: str,
    file_path: Path,
    pages: list[dict],
) -> str:
    """Generate a limited text preview based on file type."""

    file_type = file_type.lower()

    if not file_type.startswith("."):
        file_type = "." + file_type

    if file_type == ".pdf":
        preview_parts = []

        for page in pages:
            page_number = page.get("page_number", "unknown")
            page_text = page.get("text") or ""

            preview_parts.append(f"PAGE {page_number}\n")

            if page_text.strip():
                preview_parts.append(page_text[:MAX_PREVIEW_CHARS])

                if len(page_text) > MAX_PREVIEW_CHARS:
                    preview_parts.append("\n[Page preview truncated]")
            else:
                preview_parts.append(
                    "No readable text was extracted from this page."
                )

            preview_parts.append("\n\n")

        return "".join(preview_parts).strip()

    elif file_type in {".txt", ".md"}:
        text = "\n\n".join(
            page.get("text", "")
            for page in pages
            if page.get("text")
        )

        preview = text[:MAX_PREVIEW_CHARS]

        if len(text) > MAX_PREVIEW_CHARS:
            preview += "\n\n[Preview truncated]"

        return preview

    elif file_type == ".csv":
        csv_reader = CSVReader()
        rows = csv_reader.read(file_path)

        if not rows:
            return "CSV contains headers but no data rows."

        columns = list(rows[0].keys())[:MAX_CSV_COLUMNS]

        preview_lines = [
            " | ".join(columns),
            "-" * 40,
        ]

        for row in rows[:MAX_CSV_ROWS]:
            values = [
                str(row.get(column, ""))
                for column in columns
            ]
            preview_lines.append(" | ".join(values))

        if len(rows) > MAX_CSV_ROWS:
            preview_lines.append("[Additional rows not shown]")

        if len(rows[0]) > MAX_CSV_COLUMNS:
            preview_lines.append("[Additional columns are not shown]")

        return "\n".join(preview_lines)

    return "Preview is not supported for this file type."


def process_document_in_background(
    document_id: str,
    owner_id: str,
    ocr_engine: str = "tesseract",
    ocr_language: str = "eng",
    show_confidence: bool = True,
):
    """
    Extract document text, generate embeddings,
    save chunks, generate preview and update status.

    OCR settings are used when processing PDF documents.
    """

    db = SessionLocal()
    repository = DocumentRepository(session=db)

    try:
        # Fetch the document belonging to this user.
        document = repository.get_by_id(
            document_id=document_id,
            owner_id=owner_id,
        )

        if document is None:
            logger.warning(
                "Document %s was deleted or is unavailable.",
                document_id,
            )
            return

        file_path = Path(document.stored_path)

        # Initialize OCR only for PDF documents.
        pdf_reader = None
        pdf_data = None

        is_pdf = file_path.suffix.lower() == ".pdf"
        repository.update_processing_progress(
            document_id=document_id,
            owner_id=owner_id,
            stage="ocr" if is_pdf else "extracting",
            progress=15,
            message=(
                f"Reading PDF ({ocr_engine})..."
                if is_pdf
                else "Extracting document text..."
            ),
        )

        if is_pdf:
            pdf_reader = PDFReader(
                language=ocr_language,
                engine=ocr_engine,
            )

            logger.info(
                "Processing PDF %s using OCR engine: %s",
                document_id,
                ocr_engine,
            )

        importer = DocumentImporter(
            storage=DocumentStorage(Path("data/storage")),
            repository=repository,
            csv_reader=CSVReader(),
            pdf_reader=pdf_reader,
        )

        # Extract document content.
        if file_path.suffix.lower() == ".pdf":
            pdf_data = pdf_reader.read(file_path)

            pages = pdf_data["pages"]
            page_count = pdf_data["page_count"]

        else:
            pages = importer.extract_pages(file_path)
            page_count = None

        has_readable_text = any(
            (page.get("text") or "").strip()
            for page in pages
        )

        if not has_readable_text:
            raise ValueError(
                "No readable text available for execution"
            )

        # Collect OCR metadata from processed PDF pages.
        ocr_pages = [
            page for page in pages
            if page.get("ocr_engine")
        ]

        selected_engine = (
            ocr_pages[0].get("ocr_engine")
            if ocr_pages
            else None
        )

        confidence_values = [
            float(page["ocr_confidence"])
            for page in ocr_pages
            if page.get("ocr_confidence") is not None
        ]

        average_confidence = (
            sum(confidence_values) / len(confidence_values)
            if confidence_values
            else None
        )

        logger.info(
            "OCR results for document %s: engine=%s, confidence=%s",
            document_id,
            selected_engine,
            average_confidence,
        )

        # Generate embeddings and save chunks.
        ingestion_service = DocumentIngestionService(db=db)

        def report_progress(stage: str, progress: int, message: str) -> None:
            repository.update_processing_progress(
                document_id=document_id,
                owner_id=owner_id,
                stage=stage,
                progress=progress,
                message=message,
            )

        ingestion_service.process_document(
            document_id=document_id,
            owner_id=owner_id,
            pages=pages,
            progress_callback=report_progress,
        )

        # Generate preview.
        report_progress("finalizing", 97, "Generating preview...")
        preview_text = generate_preview_text(
            file_type=document.file_type,
            file_path=file_path,
            pages=pages,
        )

        # Save processing results and OCR metadata.
        repository.update_processing_result(
            document_id=document_id,
            owner_id=owner_id,
            status="completed",
            page_count=page_count,
            preview_text=preview_text,
            ocr_engine=selected_engine,
            ocr_confidence=average_confidence,
            show_ocr_confidence=show_confidence,
        )

        logger.info(
            "Document %s processed successfully using %s.",
            document_id,
            selected_engine or "no OCR",
        )

    except Exception as exc:
        logger.exception(
            "Background processing failed for document %s.",
            document_id,
        )
        failure_message = str(exc).strip()[:300] or "Processing failed."

        # Remove partially saved chunks and extracted fields.
        try:
            chunk_repository = DocumentChunkRepository(db=db)
            chunk_repository.delete_by_document_id(document_id)

            field_repository = DocumentFieldRepository(db=db)
            field_repository.delete_by_document_id(document_id)

        except Exception:
            logger.exception(
                "Could not clean up chunks/fields for document %s.",
                document_id,
            )

        # Mark document as failed.
        try:
            repository.update_processing_result(
                document_id=document_id,
                owner_id=owner_id,
                status="failed",
                page_count=None,
                preview_text=None,
            )

            document = repository.get_by_id(
                document_id=document_id,
                owner_id=owner_id,
            )

            if document is not None:
                document.has_ocr = False
                document.processing_message = failure_message
                db.commit()

        except Exception:
            db.rollback()

            logger.exception(
                "Could not update failed status for document %s.",
                document_id,
            )

    finally:
        db.close()
