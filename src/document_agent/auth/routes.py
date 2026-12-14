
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

from document_agent.api.dependencies import get_db,get_current_user
from document_agent.api.document_schemas import DocumentResponse

from document_agent.documents.repository import DocumentRepository
from document_agent.documents.importer import DocumentImporter
from document_agent.documents.storage import DocumentStorage
from document_agent.documents.csv_reader import CSVReader
from document_agent.documents.pdf_reader import PDFReader

from document_agent.services.document_ingestion import DocumentIngestionService
from document_agent.services.semantic_search import SemanticSearch
from document_agent.services.rag_service import RAGService


router = APIRouter(
    prefix="/documents",
    tags=["Documents"],
)

logger = logging.getLogger(__name__)

MAX_PREVIEW_CHARS = 2000
MAX_CSV_ROWS = 5
MAX_CSV_COLUMNS = 5




class SemanticSearchRequest(BaseModel):

    question: str = Field(
        ...,
        min_length=1,
        description="Question to search for in uploaded documents"
    )

    limit: int = Field(
        default=5,
        ge=1,
        le=20
    )

    document_id: str | None = None


class QuestionRequest(BaseModel):

    question: str = Field(
        ...,
        min_length=1,
        description="Question to ask about uploaded documents"
    )

    limit: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Number of relevant document chunks to retrieve"
    )

    document_id: str | None = None


@router.get("/", response_model=list[DocumentResponse])
def list_documents(
    file_type: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user),
):
    """Retrieve documents with optional filtering."""

    repository = DocumentRepository(session=db)

    documents = repository.list_all(
        owner_id = current_user.id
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
    """Retrieve document details and its content preview."""

    repository = DocumentRepository(session=db)

    document = repository.get_by_id(
        document_id,
        owner_id = current_user.id,
    )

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

                    if page["has_text"]:

                        page_text = page["text"]

                        page_preview = {
                            "page_number": page["page_number"],
                            "text": page_text[:MAX_PREVIEW_CHARS],
                            "text_source": page["text_source"],
                            "truncated": (
                                len(page_text) > MAX_PREVIEW_CHARS
                            ),
                            "ocr_confidence": page.get("ocr_confidence"),
                            "selected_psm": page.get("selected_psm"),
                            "selected_dpi": page["selected_dpi"],
                        }

                        if page["has_images"]:
                            page_preview["image_count"] = page["image_count"]

                    elif page["has_images"]:

                        page_preview = {
                            "page_number": page["page_number"],
                            "text": None,
                            "message": "No extractable text found.",
                            "image_count": page["image_count"],
                            "ocr_confidence": page.get("ocr_confidence"),
                            "selected_psm": page.get("selected_psm"),
                        }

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

            logger.exception(
                "Unexpected error while generating preview"
            )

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
    current_user = Depends(get_current_user),
):
    """
    Upload a document, extract its content,
    generate embeddings and store its chunks.
    """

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

    document = None

    # Clean up metadata and stored file if ingestion fails.
    def cleanup_imported_document():

        if document is None:
            return

        try:

            repository.delete_by_id(document.id)

            Path(document.stored_path).unlink(missing_ok=True)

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

            #Import the document and save its metadata.
            document = importer.import_file(temp_path,owner_id=current_user.id)

        #Extract document text.
        pages = importer.extract_pages(
            Path(document.stored_path)
        )

        #Clean text, create chunks and generate embeddings.
        ingestion_service = DocumentIngestionService(db=db)

        chunk_count = ingestion_service.process_document(
            document_id=document.id,
            pages=pages,
        )

        logger.info(
            "Document %s processed into %s chunks",
            document.id,
            chunk_count,
        )

        return document

    except FileExistsError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error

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

@router.post("/search", tags=["Semantic Search"])
def search_documents(
    request: SemanticSearchRequest,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user),
):
    """Find relevant document chunks using semantic search."""

    try:

        search_service = SemanticSearch(db)

        results = search_service.search(
            question=request.question,
            limit=request.limit,
            document_id=request.document_id,
            owner_id = current_user.id,
        )

        return {
            "question": request.question,
            "total_results": len(results),
            "results": results
        }

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    except Exception as error:

        logger.exception("Semantic search failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to search documents."
        ) from error


@router.post("/ask", tags=["Document Q&A"])
def ask_question(
    request: QuestionRequest,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user),
):
    """
    Answer questions using relevant chunks  from all 
    documents belonging to the currently logged in user
    """

    try:

        rag_service = RAGService(db)

        result = rag_service.ask_question(  
            question=request.question,
            limit=request.limit,
            owner_id = current_user.id,
        )

        return result

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    except Exception as error:

        logger.exception(
            "Document question answering failed"
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to generate an answer."
        ) from error

@router.delete("/{document_id}")
def delete_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user),
):
    """Delete a document from the database and storage."""

    repository = DocumentRepository(session=db)

    document = repository.get_by_id(
        document_id,
        owner_id = current_user.id,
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
            owner_id = current_user.id,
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
