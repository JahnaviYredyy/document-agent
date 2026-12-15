
# This file defines API endpoints and their logic.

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

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from document_agent.api.dependencies import get_db, get_current_user
from document_agent.api.document_schemas import DocumentResponse

from document_agent.documents.repository import DocumentRepository
from document_agent.documents.importer import DocumentImporter
from document_agent.documents.storage import DocumentStorage
from document_agent.documents.csv_reader import CSVReader
from document_agent.documents.pdf_reader import PDFReader

from document_agent.database.db_models import DocumentModel

from document_agent.services.document_ingestion import DocumentIngestionService
from document_agent.services.semantic_search import SemanticSearch
from document_agent.services.rag_service import RAGService


router = APIRouter(
    prefix="/documents",
    tags=["Documents"],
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

    # PDF preview: first 2000 characters per page
    if file_type == ".pdf":

        preview_parts = []

        for page in pages:

            page_number = page.get("page_number", "unknown")
            page_text = page.get("text") or ""

            preview_parts.append(
                f"PAGE {page_number}\n"
            )

            if page_text.strip():

                preview_parts.append(
                    page_text[:MAX_PREVIEW_CHARS]
                )

                if len(page_text) > MAX_PREVIEW_CHARS:
                    preview_parts.append(
                        "\n[Page preview truncated]"
                    )

            else:

                preview_parts.append(
                    "No readable text was extracted from this page."
                )

            preview_parts.append("\n\n")

        return "".join(preview_parts).strip()

    # TXT and Markdown preview: first 2000 characters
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

    # CSV preview: first 5 rows and 5 columns
    elif file_type == ".csv":

        csv_reader = CSVReader()
        rows = csv_reader.read(file_path)

        if not rows:
            return "CSV contains headers but no data rows."

        columns = list(rows[0].keys())[:MAX_CSV_COLUMNS]

        preview_lines = []

        preview_lines.append(" | ".join(columns))
        preview_lines.append("-" * 40)

        for row in rows[:MAX_CSV_ROWS]:

            values = [
                str(row.get(column, ""))
                for column in columns
            ]

            preview_lines.append(" | ".join(values))

        if len(rows) > MAX_CSV_ROWS:
            preview_lines.append(
                "[Additional rows not shown]"
            )

        if len(rows[0]) > MAX_CSV_COLUMNS:
            preview_lines.append(
                "[Additional columns are not shown]"
            )

        return "\n".join(preview_lines)

    return "Preview is not supported for this file type."


class SemanticSearchRequest(BaseModel):

    question: str = Field(
        ...,
        min_length=1,
        description="Question to search for in uploaded documents",
    )

    limit: int = Field(
        default=5,
        ge=1,
        le=20,
    )

    document_id: str | None = None


class QuestionRequest(BaseModel):

    question: str = Field(
        ...,
        min_length=1,
        description="Question to ask about uploaded documents",
    )

    limit: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Number of relevant document chunks to retrieve",
    )

    document_id: str | None = None

@router.get("/", response_model=list[DocumentResponse])
def list_documents(
    file_type: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Retrieve documents belonging to the logged-in user."""

    repository = DocumentRepository(session=db)

    documents = repository.list_all(
        owner_id=current_user.id
    )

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
    current_user=Depends(get_current_user),
):
    """Retrieve document details and its saved preview."""

    repository = DocumentRepository(session=db)

    document = repository.get_by_id(
        document_id,
        owner_id=current_user.id,
    )

    if document is None:

        raise HTTPException(
            status_code=404,
            detail=f"Document with ID '{document_id}' not found",
        )

    preview = document.preview_text

    if not preview:
        preview = "Preview is not available for this document."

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
    current_user=Depends(get_current_user),
):
    """
    Upload a document, extract its content,
    generate embeddings, save chunks and generate preview.
    """

    if not file.filename:

        raise HTTPException(
            status_code=400,
            detail="No filename provided.",
        )

    # Remove directory information from filename.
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

    document = None

    # Clean up document metadata and stored file
    # if processing fails.
    def cleanup_imported_document():

        if document is None:
            return

        try:

            db.rollback()

            repository.delete_by_id(
                document.id,
                owner_id=current_user.id,
            )

            Path(document.stored_path).unlink(
                missing_ok=True
            )

        except Exception:

            logger.exception(
                "Unable to clean up failed document ingestion"
            )

    try:

        with tempfile.TemporaryDirectory() as temp_dir:

            temp_path = Path(temp_dir) / filename

            with temp_path.open("wb") as destination:

                shutil.copyfileobj(
                    file.file,
                    destination,
                )

            # Import document and save metadata.
            document = importer.import_file(
                temp_path,
                owner_id=current_user.id,
            )

        # Extract text from the stored document.
        pages = importer.extract_pages(
            Path(document.stored_path)
        )

        # Generate embeddings and save document chunks.
        ingestion_service = DocumentIngestionService(
            db=db
        )

        chunk_count = ingestion_service.process_document(
            document_id=document.id,
            pages=pages,
        )

        # Generate preview from already extracted content.
        preview_text = generate_preview_text(
            file_type=document.file_type,
            file_path=Path(document.stored_path),
            pages=pages,
        )

        # Fetch the SQLAlchemy ORM object.
        # Do not call db.refresh() on the domain Document object.
        db_document = db.get(
            DocumentModel,
            document.id,
        )

        if db_document is None:

            raise HTTPException(
                status_code=500,
                detail="Uploaded document was not found in the database.",
            )

        # Save preview in PostgreSQL.
        db_document.preview_text = preview_text

        db.commit()

        # Refresh the SQLAlchemy object.
        db.refresh(db_document)

        logger.info(
            "Document %s processed into %s chunks",
            document.id,
            chunk_count,
        )

        # Prepare API response.
        response_data = DocumentResponse.model_validate(
            db_document
        ).model_dump()

        response_data["preview"] = preview_text

        return response_data

    except FileExistsError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error

    except HTTPException:

        cleanup_imported_document()
        raise

    except (ValueError, UnicodeDecodeError) as error:

        cleanup_imported_document()

        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except Exception as error:

        logger.exception(
            "Unexpected error while uploading document"
        )

        cleanup_imported_document()

        raise HTTPException(
            status_code=500,
            detail="Unable to import document.",
        ) from error

    finally:

        file.file.close()

@router.post(
    "/search",
    tags=["Semantic Search"],
)
def search_documents(
    request: SemanticSearchRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Find relevant document chunks using semantic search."""

    try:

        search_service = SemanticSearch(db)

        results = search_service.search(
            question=request.question,
            limit=request.limit,
            document_id=request.document_id,
            owner_id=current_user.id,
        )

        return {
            "question": request.question,
            "total_results": len(results),
            "results": results,
        }

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except Exception as error:

        logger.exception(
            "Semantic search failed"
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to search documents.",
        ) from error



@router.post(
    "/ask",
    tags=["Document Q&A"],
)
def ask_question(
    request: QuestionRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """
    Answer questions using relevant chunks from all
    documents belonging to the logged-in user.
    """

    try:

        rag_service = RAGService(db)

        result = rag_service.ask_question(
            question=request.question,
            limit=request.limit,
            owner_id=current_user.id,
        )

        return result

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except Exception as error:

        logger.exception(
            "Document question answering failed"
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to generate an answer.",
        ) from error


@router.delete("/{document_id}")
def delete_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Delete a document from the database and storage."""

    repository = DocumentRepository(session=db)

    document = repository.get_by_id(
        document_id,
        owner_id=current_user.id,
    )

    if document is None:

        raise HTTPException(
            status_code=404,
            detail=f"Document with ID '{document_id}' not found",
        )

    file_path = Path(document.stored_path)
    filename = document.original_name

    try:

        deleted = repository.delete_by_id(
            document_id,
            owner_id=current_user.id,
        )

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

        logger.exception(
            "Unable to delete stored document"
        )

        raise HTTPException(
            status_code=500,
            detail=(
                "Document record was deleted, but the stored file "
                "could not be deleted."
            ),
        ) from error

    except Exception as error:

        logger.exception(
            "Unexpected error while deleting document"
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to delete document",
        ) from error
