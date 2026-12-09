# This file defines API endpoints and their logic
import logging
import shutil
import tempfile
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from document_agent.api.dependencies import get_db
from document_agent.api.document_schemas import DocumentResponse
from document_agent.documents.repository import DocumentRepository
from document_agent.documents.importer import DocumentImporter
from document_agent.documents.storage import DocumentStorage
from document_agent.documents.csv_reader import CSVReader
from document_agent.documents.pdf_reader import PDFReader


router = APIRouter(
    prefix="/documents",
    tags=["Documents"],
)

logger = logging.getLogger(__name__)

MAX_PREVIEW_CHARS = 2000
MAX_CSV_ROWS = 5
MAX_CSV_COLUMNS = 5


@router.get("/", response_model=list[DocumentResponse])
def list_documents(
    file_type: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """Retrieve documents with optional filtering."""

    repository = DocumentRepository(session=db)

    documents = repository.list_all()

    if file_type:
        file_type = file_type.lower()

        documents = [
            document
            for document in documents
            if document.file_type.lower() == file_type
        ]

    return documents[:limit]


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: str,
    db: Session = Depends(get_db),
):
    """Retrieve document details and its content preview."""

    repository = DocumentRepository(session=db)

    document = repository.get_by_id(document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail=f"Document with ID '{document_id}' not found",
        )

    file_path = Path(document.stored_path)

    if not file_path.is_file():
        preview = {
            "error": "Stored file is missing or is not a valid file."
        }

    else:
        file_type = document.file_type.lower()

        if not file_type.startswith("."):
            file_type = "." + file_type

        try:
            # TXT and Markdown preview.
            if file_type in {".txt", ".md"}:
                text = file_path.read_text(
                    encoding="utf-8",
                    errors="replace",
                )

                preview = {
                    "text": text[:MAX_PREVIEW_CHARS],
                    "truncated": len(text) > MAX_PREVIEW_CHARS,
                }

            # CSV preview.
            elif file_type == ".csv":
                csv_reader = CSVReader()
                rows = csv_reader.read(file_path)

                if not rows:
                    preview = {
                        "columns": [],
                        "rows": [],
                        "message": "CSV contains headers but no data rows.",
                    }

                else:
                    columns = list(rows[0].keys())[:MAX_CSV_COLUMNS]

                    preview_rows = [
                        {
                            column: row[column]
                            for column in columns
                        }
                        for row in rows[:MAX_CSV_ROWS]
                    ]

                    preview = {
                        "columns": columns,
                        "rows": preview_rows,
                        "truncated_rows": len(rows) > MAX_CSV_ROWS,
                        "truncated_columns": (
                            len(rows[0]) > MAX_CSV_COLUMNS
                        ),
                    }

            # PDF preview.
            elif file_type == ".pdf":
                pdf_reader = PDFReader()
                pdf_data = pdf_reader.read(file_path)

                preview_pages = []

                for page in pdf_data["pages"]:

                    # First check whether the page contains extractable text.
                    if page["has_text"]:
                        page_text = page["text"]

                        page_preview = {
                            "page_number": page["page_number"],
                            "text": page_text[:MAX_PREVIEW_CHARS],
                            "text_source":page["text_source"],
                            "truncated": (
                                len(page_text) > MAX_PREVIEW_CHARS
                            ),
                            "ocr_confidence":page.get("ocr_confidence"),
                            "selected_psm":page.get("selected_psm"),
                            "selected_dpi":page["selected_dpi"],
                        }

                        # Preserve image information if the page
                        # contains both text and images.
                        if page["has_images"]:
                            page_preview["image_count"] = page["image_count"]

                    # If no text exists, report the image information.
                    elif page["has_images"]:
                        page_preview = {
                            "page_number": page["page_number"],
                            "text": None,
                            "message": "No extractable text found.",
                            "image_count": page["image_count"],
                            "ocr_confidence":page.get("ocr_confidence"),
                            "selected_psm":page.get("selected_psm"),
                        }

                    # If neither text nor images exist.
                    else:
                        page_preview = {
                            "page_number": page["page_number"],
                            "text": None,
                            "message": "No extractable text found.",
                        }

                    preview_pages.append(page_preview)

                preview = {
                    "page_count": pdf_data["page_count"],
                    "pages": preview_pages,
                }

            else:
                preview = {
                    "message": "Preview is not supported for this file type."
                }

        except (OSError, ValueError) as error:
            preview = {
                "error": f"Unable to read document: {error}"
            }

        except Exception as error:
            logger.exception("Unexpected error while generating preview")

            preview = {
                "error": f"Unable to generate preview: {error}"
            }

    response_data = DocumentResponse.model_validate(
        document
    ).model_dump()

    response_data["preview"] = preview

    return response_data


@router.post(
    "/",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Upload and import a document."""

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No filename provided.",
        )

    # Remove directory information from the filename.
    filename = Path(
        file.filename.replace("\\", "/")
    ).name

    if not filename:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename.",
        )

    repository = DocumentRepository(session=db)

    importer = DocumentImporter(
        storage=DocumentStorage(Path("data/storage")),
        repository=repository,
        csv_reader=CSVReader(),
        pdf_reader=PDFReader(),
    )

    try:
        with tempfile.TemporaryDirectory() as temp_dir:

            temp_path = Path(temp_dir) / filename

            with temp_path.open("wb") as destination:
                shutil.copyfileobj(
                    file.file,
                    destination,
                )

            document = importer.import_file(temp_path)

        return document

    except FileExistsError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error

    except (ValueError, UnicodeDecodeError) as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except Exception as error:
        logger.exception("Unexpected error while uploading")

        raise HTTPException(
            status_code=500,
            detail="Unable to import document.",
        ) from error

    finally:
        file.file.close()


@router.delete("/{document_id}")
def delete_document(
    document_id: str,
    db: Session = Depends(get_db),
):
    """Delete a document from the database and storage."""

    repository = DocumentRepository(session=db)
    document = repository.get_by_id(document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail=f"Document with ID '{document_id}' not found",
        )

    file_path = Path(document.stored_path)
    filename = document.original_name

    try:
        deleted = repository.delete_by_id(document_id)

        if not deleted:
            raise HTTPException(
                status_code=404,
                detail=f"Document with ID '{document_id}' not found",
            )

        if file_path.is_file():
            file_path.unlink()

        return {
            "message": "Document deleted successfully",
            "document_id": document_id,
            "filename": filename,
        }

    except HTTPException:
        raise

    except OSError as error:
        logger.exception("Unable to delete stored document")

        raise HTTPException(
            status_code=500,
            detail=(
                "Document record was deleted, but the stored file "
                "could not be deleted."
            ),
        ) from error

    except Exception as error:
        logger.exception("Unexpected error while deleting document")

        raise HTTPException(
            status_code=500,
            detail="Unable to delete document",
        ) from error