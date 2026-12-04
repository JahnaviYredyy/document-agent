
from document_agent.storage import DocumentStorage


def test_calculate_hash(tmp_path):
    # Create a sample file.
    file_path = tmp_path / "sample.txt"
    file_path.write_text("Hello World", encoding="utf-8")

    # Create DocumentStorage instance.
    storage = DocumentStorage(tmp_path / "storage")

    # Calculate its hash.
    result = storage.calculate_hash(file_path)

    # SHA-256 hash should contain 64 hexadecimal characters.
    assert len(result) == 64
    assert all(char in "0123456789abcdef" for char in result)


def test_same_content_same_hash(tmp_path):
    # Create two files with the same content.
    file1 = tmp_path / "file1.txt"
    file2 = tmp_path / "file2.txt"

    file1.write_text("Hello", encoding="utf-8")
    file2.write_text("Hello", encoding="utf-8")

    storage = DocumentStorage(tmp_path / "storage")

    hash1 = storage.calculate_hash(file1)
    hash2 = storage.calculate_hash(file2)

    # Both hashes should be equal.
    assert hash1 == hash2


def test_different_content_different_hash(tmp_path):
    file1 = tmp_path / "file1.txt"
    file2 = tmp_path / "file2.txt"

    file1.write_text("Hello", encoding="utf-8")
    file2.write_text("Goodbye", encoding="utf-8")

    storage = DocumentStorage(tmp_path / "storage")

    hash1 = storage.calculate_hash(file1)
    hash2 = storage.calculate_hash(file2)

    # Different content should produce different hashes.
    assert hash1 != hash2


def test_copy_to_storage(tmp_path):
    # Create an original file.
    source_file = tmp_path / "sample.txt"
    source_file.write_text(
        "Document testing",
        encoding="utf-8",
    )

    # Create temporary managed storage.
    storage_dir = tmp_path / "storage"
    storage = DocumentStorage(storage_dir)

    # Calculate hash and copy the file.
    file_hash = storage.calculate_hash(source_file)
    stored_file = storage.copy_to_storage(
        source_file,
        file_hash,
    )

    # Check whether the file was copied.
    assert stored_file.exists()

    # Check the copied content.
    assert stored_file.read_text(encoding="utf-8") == "Document testing"

    # Check the destination filename.
    assert stored_file.name == f"{file_hash}_sample.txt"

    # Check that the file is inside the storage directory.
    assert stored_file.parent == storage_dir
