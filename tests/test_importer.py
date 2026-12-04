
import hashlib
import shutil
from pathlib import Path
from unittest.mock import Mock

import pytest

from document_agent.csv_reader import CSVReader
from document_agent.importer import DocumentImporter
from document_agent.pdf_reader import PDFReader
from document_agent.repository import DocumentRepository
from document_agent.storage import DocumentStorage


def setup_importer(tmp_path):
    # Create a temporary folder for managed document storage.
    storage_dir = tmp_path / "storage"

    # Mock storage so tests don't depend on the real storage implementation.
    storage = Mock(spec=DocumentStorage)

    # Calculate the actual SHA-256 hash of each file.
    storage.calculate_hash.side_effect = lambda file_path: (
        hashlib.sha256(Path(file_path).read_bytes()).hexdigest()
    )

    # Copy files into the temporary storage folder.
    def copy_file(file_path, file_hash):
        storage_dir.mkdir(parents=True, exist_ok=True)

        destination = storage_dir / f"{file_hash}_{file_path.name}"

        shutil.copy2(file_path, destination)

        return destination

    storage.copy_to_storage.side_effect = copy_file

    # Mock the PostgreSQL repository.
    repository = Mock(spec=DocumentRepository)
    repository.list_all.return_value = []

    # Use the actual CSV and PDF readers.
    csv_reader = CSVReader()
    pdf_reader = PDFReader()

    importer = DocumentImporter(
        storage=storage,
        repository=repository,
        csv_reader=csv_reader,
        pdf_reader=pdf_reader,
    )

    return importer, repository, storage


def test_import_supported_file(tmp_path):
    importer, repository, storage = setup_importer(tmp_path)

    input_folder = tmp_path / "input"
    input_folder.mkdir()

    # Create a supported text file.
    file_path = input_folder / "notes.txt"
    file_path.write_text("This is a test document.", encoding="utf-8")

    imported_count = importer.import_folder(input_folder)

    assert imported_count == 1
    repository.add.assert_called_once()

    # Check the document metadata passed to the repository.
    document = repository.add.call_args.args[0]

    assert document.original_name == "notes.txt"
    assert document.file_type == ".txt"
    assert document.status == "success"

    storage.calculate_hash.assert_called_once_with(file_path.resolve())
    storage.copy_to_storage.assert_called_once()


def test_skip_duplicate_file(tmp_path):
    importer, repository, storage = setup_importer(tmp_path)

    input_folder = tmp_path / "input"
    input_folder.mkdir()

    # Both files contain exactly the same content.
    (input_folder / "first.txt").write_text(
        "Same content",
        encoding="utf-8",
    )

    (input_folder / "second.txt").write_text(
        "Same content",
        encoding="utf-8",
    )

    imported_count = importer.import_folder(input_folder)

    # Only the first file should be imported.
    assert imported_count == 1
    assert repository.add.call_count == 1
    assert storage.copy_to_storage.call_count == 1


def test_skip_unsupported_file(tmp_path):
    importer, repository, storage = setup_importer(tmp_path)

    input_folder = tmp_path / "input"
    input_folder.mkdir()

    # PNG is not in the supported file types.
    (input_folder / "photo.png").write_bytes(b"fake image content")

    imported_count = importer.import_folder(input_folder)

    assert imported_count == 0
    repository.add.assert_not_called()
    storage.copy_to_storage.assert_not_called()


def test_continue_after_invalid_csv(tmp_path):
    importer, repository, storage = setup_importer(tmp_path)

    input_folder = tmp_path / "input"
    input_folder.mkdir()

    # This CSV has two headers but three values in its data row.
    invalid_csv = input_folder / "invalid.csv"
    invalid_csv.write_text(
        "id,name\n001,Asha,Extra",
        encoding="utf-8",
    )

    # This valid text file should still be imported.
    valid_file = input_folder / "valid.txt"
    valid_file.write_text(
        "This file is valid.",
        encoding="utf-8",
    )

    imported_count = importer.import_folder(input_folder)

    # The invalid CSV should not stop the batch import.
    assert imported_count == 1
    assert repository.add.call_count == 1

    document = repository.add.call_args.args[0]

    assert document.original_name == "valid.txt"


def test_missing_folder_raises_error(tmp_path):
    importer, repository, storage = setup_importer(tmp_path)

    missing_folder = tmp_path / "missing"

    with pytest.raises(FileNotFoundError):
        importer.import_folder(missing_folder)

    repository.add.assert_not_called()
