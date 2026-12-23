
# This file defines API endpoints and their logic.

import logging
import shutil
import tempfile
from pathlib import Path

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
    Form,
)

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from fastapi.responses import FileResponse
from document_agent.api.dependencies import get_db, get_current_user
from document_agent.api.document_schemas import DocumentResponse
from document_agent.documents.repository import DocumentRepository
from document_agent.documents.importer import DocumentImporter
from document_agent.documents.storage import DocumentStorage
from document_agent.documents.csv_reader import CSVReader
from document_agent.documents.pdf_ocr_inspector import inspect_file_for_ocr
from document_agent.documents.pdf_reader import PDFReader
from document_agent.services.semantic_search import SemanticSearch
from document_agent.services.llm_service import RateLimitExceededError
from document_agent.services.rag_service import RAGService
from document_agent.services.document_background import process_document_in_background

router = APIRouter(
    prefix="/documents",
)

logger = logging.getLogger(__name__)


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

class UploadFileResult(BaseModel):
    filename:str
    success:bool
    document:DocumentResponse | None = None
    error:str | None = None


class ReprocessRequest(BaseModel):
    ocr_engine: str | None = None
    ocr_language: str = "eng"
    show_confidence: bool | None = None

@router.get(
    "/",
    response_model=list[DocumentResponse],
    tags=["Documents"],
)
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
@router.get(
    "/{document_id}/file",
    tags=["Documents"],
)

def get_document_file(
    document_id:str,
    db:Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    """Serve the original PDF for preview"""

    repository = DocumentRepository(session=db)
    document=repository.get_by_id(
        document_id,
        owner_id=current_user.id,
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )
    
    if document.file_type.lower().lstrip(".")!= "pdf":
        raise HTTPException(
            status_code=400,
            detail="Original file preview is currently available only for pdf documents"
        )

    file_path =Path(document.stored_path)

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Original PDF file not found",
        )

    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        filename=document.original_name,
        content_disposition_type="inline",
    )


@router.get(
    "/{document_id}",
    response_model=DocumentResponse,
    tags=["Documents"],
    )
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
    response_model=list[UploadFileResult],
    status_code=status.HTTP_200_OK,
    tags=["Documents"],
)
def upload_document(
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),

    # OCR configuration received from frontend.
    ocr_engine: str = Form("tesseract"),
    ocr_language: str = Form("eng"),
    show_confidence: bool = Form(True),

    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """
    Upload multiple documents and schedule their processing.
    Each file is handled independently.
    """

    if not files:
        raise HTTPException(
            status_code=400,
            detail="No files provided.",
        )

    # Validate the selected OCR engine.
    supported_engines = {"tesseract", "rapidocr"}

    ocr_engine = ocr_engine.lower().strip()

    if ocr_engine not in supported_engines:
        raise HTTPException(
            status_code=400,
            detail=(
                "Unsupported OCR engine. "
                "Choose tesseract or rapidocr."
            ),
        )

    repository = DocumentRepository(session=db)

    # OCR is initialized later in the background worker,
    # using the engine selected by the user.
    importer = DocumentImporter(
        storage=DocumentStorage(Path("data/storage")),
        repository=repository,
        csv_reader=CSVReader(),
        pdf_reader=None,
    )

    results = []

    for file in files:

        filename = file.filename or "unknown"
        document = None

        try:
            if not file.filename:
                raise ValueError("No filename provided.")

            filename = Path(
                file.filename.replace("\\", "/")
            ).name

            if not filename:
                raise ValueError("Invalid filename.")

            with tempfile.TemporaryDirectory() as temp_dir:

                temp_path = Path(temp_dir) / filename

                with temp_path.open("wb") as destination:
                    shutil.copyfileobj(
                        file.file,
                        destination,
                    )

                document = importer.import_file(
                    temp_path,
                    owner_id=current_user.id,
                )

            # Schedule background processing with OCR settings.
            background_tasks.add_task(
                process_document_in_background,
                document.id,
                current_user.id,
                ocr_engine,
                ocr_language,
                show_confidence,
            )

            logger.info(
                "Document %s uploaded successfully. OCR engine: %s",
                document.id,
                ocr_engine,
            )

            results.append(
                UploadFileResult(
                    filename=filename,
                    success=True,
                    document=DocumentResponse(
                        id=document.id,
                        original_name=document.original_name,
                        file_type=document.file_type,
                        size_bytes=document.size_bytes,
                        status="processing",
                        imported_at=document.imported_at,
                        page_count=None,
                        preview=None,
                        has_ocr=False,
                        processing_stage="queued",
                        processing_progress=0,
                        processing_message="Queued for processing...",
                    ),
                )
            )

        except FileExistsError as error:

            results.append(
                UploadFileResult(
                    filename=filename,
                    success=False,
                    error=str(error),
                )
            )

        except (ValueError, UnicodeDecodeError) as error:

            results.append(
                UploadFileResult(
                    filename=filename,
                    success=False,
                    error=str(error),
                )
            )

        except Exception:

            logger.exception(
                "Unexpected error while uploading %s",
                filename,
            )

            if document is not None:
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
                        "Unable to clean up failed upload."
                    )

            results.append(
                UploadFileResult(
                    filename=filename,
                    success=False,
                    error="Unable to import document.",
                )
            )

        finally:
            file.file.close()

    return results


@router.post(
    "/inspect-ocr",
    tags=["Documents"],
)
def inspect_documents_for_ocr(
    files: list[UploadFile] = File(...),
    current_user=Depends(get_current_user),
):
    """Quickly check selected files for embedded images or scanned pages (no OCR run)."""
    del current_user  # Auth dependency enforces logged-in user.

    if not files:
        raise HTTPException(
            status_code=400,
            detail="No files provided.",
        )

    results = []
    for file in files:
        filename = Path((file.filename or "unknown").replace("\\", "/")).name
        try:
            content = file.file.read()
            info = inspect_file_for_ocr(file_bytes=content, filename=filename)
            results.append(info)
        except Exception as error:
            logger.exception("OCR inspection failed for %s", filename)
            results.append({
                "filename": filename,
                "page_count": None,
                "needs_ocr": False,
                "image_pages": [],
                "scanned_pages": [],
                "encrypted": False,
                "error": str(error),
            })
        finally:
            file.file.close()

    return {
        "needs_ocr": any(item.get("needs_ocr") for item in results),
        "files": results,
    }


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
    Answer questions using structured extracted fields and 
    relevant chunks from all documents belonging to the logged-in user.
    """

    try:

        rag_service = RAGService(db)

        result = rag_service.ask_question(
            question=request.question,
            limit=request.limit,
            document_id = request.document_id,
            owner_id=current_user.id,
        )

        return result

    except RateLimitExceededError as error:

        raise HTTPException(
            status_code=429,
            detail=str(error),
        ) from error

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





@router.post(
    "/{document_id}/reprocess",
    response_model=DocumentResponse,
    status_code=status.HTTP_202_ACCEPTED,
    tags=["Documents"],
)
def reprocess_document(
    document_id: str,
    background_tasks: BackgroundTasks,
    request: ReprocessRequest | None = None,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Re-run extraction, chunking, embeddings, and field indexing in place."""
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

    if document.status == "processing":
        raise HTTPException(
            status_code=409,
            detail="Document is already being processed.",
        )

    if not Path(document.stored_path).is_file():
        raise HTTPException(
            status_code=404,
            detail="Original document file is missing from storage.",
        )

    supported_engines = {"tesseract", "rapidocr"}
    requested_engine = (
        request.ocr_engine if request and request.ocr_engine else None
    )
    ocr_engine = (
        requested_engine or document.ocr_engine or "tesseract"
    ).lower().strip()
    if ocr_engine not in supported_engines:
        raise HTTPException(
            status_code=400,
            detail="Unsupported OCR engine. Choose tesseract or rapidocr.",
        )

    ocr_language = (
        request.ocr_language if request and request.ocr_language else "eng"
    ).strip() or "eng"
    show_confidence = (
        request.show_confidence
        if request and request.show_confidence is not None
        else document.show_ocr_confidence
    )

    updated = repository.prepare_for_reprocess(
        document_id=document_id,
        owner_id=current_user.id,
    )
    if updated is None:
        raise HTTPException(
            status_code=404,
            detail=f"Document with ID '{document_id}' not found",
        )

    background_tasks.add_task(
        process_document_in_background,
        document_id,
        current_user.id,
        ocr_engine,
        ocr_language,
        show_confidence,
    )

    logger.info(
        "Document %s queued for reprocessing. OCR engine: %s",
        document_id,
        ocr_engine,
    )
    return updated


@router.delete(
    "/{document_id}",
    tags=["Documents"],
)
def delete_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Delete a user's document from the database and storage."""

    repository = DocumentRepository(session=db)

    # 1. Fetch the document belonging to the logged-in user.
    document = repository.get_by_id(
        document_id,
        owner_id=current_user.id,
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail=f"Document with ID '{document_id}' not found",
        )

    # 2. Prevent deletion while background processing is running.
    if document.status == "processing":
        raise HTTPException(
            status_code=409,
            detail=(
                "Cannot delete a document while it is being processed. "
                "Please try again later."
            ),
        )

    file_path = Path(document.stored_path)

    temporary_path = file_path.with_name(
        f".{file_path.name}.{document_id}.deleting"
    )

    file_moved = False

    try:
        # 3. Temporarily move the file before deleting the database record.
        if file_path.is_file():

            if temporary_path.exists():
                raise OSError(
                    "Temporary deletion file already exists."
                )

            try:
                file_path.replace(temporary_path)
                file_moved = True

            except FileNotFoundError:
                # The file or its parent directory may already be missing.
                # Continue with database deletion.
                logger.warning(
                    "Physical document file is missing: %s",
                    file_path,
                )

        else:
            logger.warning(
                "Document file does not exist. "
                "Continuing with database deletion: %s",
                file_path,
            )

        # 4. Delete the database record.
        deleted = repository.delete_by_id(
            document_id,
            owner_id=current_user.id,
        )

        if not deleted:
            # Restore the file if database deletion did not happen.
            if file_moved and temporary_path.exists():
                temporary_path.replace(file_path)

            raise HTTPException(
                status_code=404,
                detail=f"Document with ID '{document_id}' not found",
            )

        # 5. Permanently remove the temporarily renamed file.
        if file_moved:
            try:
                temporary_path.unlink(missing_ok=True)

            except OSError:
                logger.exception(
                    "Document record deleted, but physical file cleanup failed: %s",
                    temporary_path,
                )

        return {
            "message": "Document deleted successfully",
            "document_id": document_id,
            "filename": document.original_name,
        }

    except HTTPException:
        raise

    except Exception as error:

        # Restore the original file if database deletion failed.
        if file_moved and temporary_path.exists():
            try:
                temporary_path.replace(file_path)

            except OSError:
                logger.exception(
                    "Unable to restore document file: %s",
                    file_path,
                )

        logger.exception(
            "Unable to delete document '%s'",
            document_id,
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to delete document.",
        ) from error
