
import pytest

from datetime import datetime, timezone
from sqlalchemy.exc import IntegrityError

from document_agent.models import Document


def create_sample_document(
    document_id="doc-001",
    name="sample.txt",
    file_hash="a" * 64,
):
    """Create a sample document for testing."""

    return Document(
        id=document_id,
        original_name=name,
        file_type=".txt",
        sha256=file_hash,
        size_bytes=100,
        stored_path=f"data/storage/{name}",
        status="Imported",
        imported_at=datetime.now(timezone.utc).isoformat(),
        page_count=None,
    )


def test_list_empty_documents(repository):
    """Check whether an empty database returns an empty list."""

    documents = repository.list_all()

    assert documents == []


def test_add_document(repository):
    """Check whether a document can be inserted."""

    document = create_sample_document()

    repository.add(document)

    saved_document = repository.get_by_id(document.id)

    assert saved_document is not None
    assert saved_document.id == document.id
    assert saved_document.original_name == "sample.txt"
    assert saved_document.file_type == ".txt"


def test_get_document_by_id(repository):
    """Check document retrieval using its ID."""

    document = create_sample_document()

    repository.add(document)

    result = repository.get_by_id("doc-001")

    assert result is not None
    assert result.id == "doc-001"


def test_get_document_by_sha256(repository):
    """Check document retrieval using SHA-256."""

    document = create_sample_document()

    repository.add(document)

    result = repository.get_by_sha256("a" * 64)

    assert result is not None
    assert result.original_name == "sample.txt"


def test_duplicate_document_not_inserted(repository):
    """Check that duplicate file content is rejected."""

    document1 = create_sample_document()

    document2 = create_sample_document(
        document_id="doc-002",
        name="another_name.txt",
    )

    repository.add(document1)

    # SHA-256 is unique in the database
    with pytest.raises(IntegrityError):
        repository.add(document2)

    # Original document should still exist
    saved_document = repository.get_by_sha256("a" * 64)

    assert saved_document is not None
    assert saved_document.id == "doc-001"


def test_list_all_documents(repository):
    """Check whether all documents are retrieved."""

    document1 = create_sample_document()

    document2 = create_sample_document(
        document_id="doc-002",
        name="notes.txt",
        file_hash="b" * 64,
    )

    repository.add(document1)
    repository.add(document2)

    documents = repository.list_all()

    assert len(documents) == 2
