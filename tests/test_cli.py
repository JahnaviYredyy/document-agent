
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import document_agent.cli as cli

from document_agent.importer import DocumentImporter
from document_agent.repository import DocumentRepository


def setup_cli():
    # Create DocumentCLI without running __init__.
    # This prevents a real PostgreSQL connection.
    application = cli.DocumentCLI.__new__(cli.DocumentCLI)

    # Inject mocked dependencies.
    application.repository = Mock(spec=DocumentRepository)
    application.importer = Mock(spec=DocumentImporter)

    return application


def test_list_empty_documents(capsys):
    application = setup_cli()
    application.repository.list_all.return_value = []

    application.list_documents()

    output = capsys.readouterr().out

    assert "No documents found." in output


def test_list_documents(capsys):
    application = setup_cli()

    # Create a sample document object.
    document = SimpleNamespace(
        id="doc-001",
        original_name="notes.txt",
        file_type=".txt",
        size_bytes=100,
        status="success",
    )

    application.repository.list_all.return_value = [document]

    application.list_documents()

    output = capsys.readouterr().out

    assert "notes.txt" in output
    assert "doc-001" in output
    assert ".txt" in output
    assert "100" in output
    assert "success" in output


def test_inspect_missing_document(capsys):
    application = setup_cli()
    application.repository.get_by_id.return_value = None

    application.inspect_document("wrong-id")

    output = capsys.readouterr().out

    assert "Document not found." in output


def test_import_command(monkeypatch):
    application = setup_cli()

    # Replace DocumentCLI construction with our prepared instance.
    monkeypatch.setattr(
        cli,
        "DocumentCLI",
        lambda: application,
    )

    # Provide command-line arguments.
    monkeypatch.setattr(
        "sys.argv",
        ["docagent", "import", "samples"],
    )

    # Run the actual CLI entry point and argument parser.
    cli.main()

    # Check that the correct folder was passed to the importer.
    application.importer.import_folder.assert_called_once_with(
        Path("samples")
    )

    # The database repository should be closed after execution.
    application.repository.close.assert_called_once()
