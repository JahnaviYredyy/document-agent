
from datetime import datetime, timezone
from uuid import UUID

import pytest

from document_agent.models import Document


def create_valid_document(**overrides):
    data = {
        "original_name": "notes.txt",
        "file_type": ".txt",
        "sha256": "a" * 64,
        "size_bytes": 100,
        "stored_path": "data/storage/notes.txt",
        "status": "success",
    }

    data.update(overrides)

    return Document.create(**data)


def test_create_document():
    document = create_valid_document()

    assert document.original_name == "notes.txt"
    assert document.file_type == ".txt"
    assert document.sha256 == "a" * 64
    assert document.size_bytes == 100
    assert document.stored_path == "data/storage/notes.txt"
    assert document.status == "success"
    assert document.page_count is None


def test_document_generates_unique_ids():
    first_document = create_valid_document()
    second_document = create_valid_document()

    assert first_document.id != second_document.id

    # Check that the generated IDs are valid UUIDs.
    UUID(first_document.id)
    UUID(second_document.id)


def test_document_generates_utc_timestamp():
    document = create_valid_document()

    imported_at = datetime.fromisoformat(document.imported_at)

    assert imported_at.tzinfo is not None
    assert imported_at.utcoffset() == timezone.utc.utcoffset(imported_at)


def test_document_with_page_count():
    document = create_valid_document(
        file_type=".pdf",
        page_count=5,
    )

    assert document.page_count == 5


def test_empty_document_name_raises_error():
    with pytest.raises(ValueError, match="Document name cannot be empty"):
        create_valid_document(original_name="   ")


def test_invalid_file_type_raises_error():
    with pytest.raises(ValueError, match="File type must start with a dot"):
        create_valid_document(file_type="txt")


def test_invalid_hash_length_raises_error():
    with pytest.raises(ValueError, match="64 characters"):
        create_valid_document(sha256="abc123")


def test_invalid_hash_characters_raise_error():
    with pytest.raises(ValueError, match="Invalid SHA-256 hash"):
        create_valid_document(sha256="g" * 64)


def test_negative_file_size_raises_error():
    with pytest.raises(ValueError, match="File size cannot be negative"):
        create_valid_document(size_bytes=-1)


def test_empty_stored_path_raises_error():
    with pytest.raises(ValueError, match="Stored path cannot be empty"):
        create_valid_document(stored_path="   ")


def test_empty_status_raises_error():
    with pytest.raises(ValueError, match="Document status cannot be empty"):
        create_valid_document(status="   ")


def test_negative_page_count_raises_error():
    with pytest.raises(ValueError, match="Page count cannot be negative"):
        create_valid_document(
            file_type=".pdf",
            page_count=-1,
        )


def test_uppercase_sha256_is_accepted():
    document = create_valid_document(sha256="A" * 64)

    assert document.sha256 == "A" * 64
