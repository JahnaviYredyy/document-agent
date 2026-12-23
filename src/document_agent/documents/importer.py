
from pathlib import Path
from typing import Optional

from document_agent.models import Document
from document_agent.documents.storage import DocumentStorage
from document_agent.documents.repository import DocumentRepository
from document_agent.documents.csv_reader import CSVReader
from document_agent.documents.pdf_reader import PDFReader


class DocumentImporter:

    SUPPORTED_TYPES = {".txt", ".md", ".pdf", ".csv"}

    def __init__(
        self,
        storage: DocumentStorage,
        repository: DocumentRepository,
        csv_reader: CSVReader,
        pdf_reader: Optional[PDFReader] = None,
    ):
        self.storage = storage
        self.repository = repository
        self.csv_reader = csv_reader
        self.pdf_reader = pdf_reader

    def import_file(
        self,
        file_path: Path,
        owner_id: str,
    ) -> Document:
        """Validate and store a document without performing OCR."""

        if not owner_id:
            raise ValueError("Owner id is required")

        file_path = file_path.resolve()

        if not file_path.exists() or not file_path.is_file():
            raise FileNotFoundError(
                f"File does not exist: {file_path}"
            )

        file_type = file_path.suffix.lower()

        if file_type not in self.SUPPORTED_TYPES:
            raise ValueError(
                f"Unsupported file type: {file_type}"
            )

        # Calculate the document hash.
        file_hash = self.storage.calculate_hash(file_path)

        # Check for duplicate content belonging to this user.
        existing_document = self.repository.get_by_sha256(
            file_hash,
            owner_id,
        )

        if existing_document is not None:
            raise FileExistsError(
                f"Duplicate document: {file_path.name}"
            )

        # Validate file content without performing PDF OCR.
        if file_type in {".txt", ".md"}:
            file_path.read_text(encoding="utf-8")

        elif file_type == ".csv":
            self.csv_reader.read(file_path)

        # PDF extraction is intentionally postponed
        # until background processing.

        # Copy the original file to managed storage.
        stored_path = self.storage.copy_to_storage(
            file_path,
            file_hash,
            owner_id,
        )

        try:
            document = Document.create(
                original_name=file_path.name,
                file_type=file_type,
                sha256=file_hash,
                size_bytes=file_path.stat().st_size,
                stored_path=str(stored_path),
                status="processing",
                page_count=None,
                owner_id=owner_id,
            )

            self.repository.add(document)

        except Exception:
            Path(stored_path).unlink(missing_ok=True)
            raise

        return document

    def extract_pages(
        self,
        file_path: Path,
    ) -> list[dict]:
        """Extract document content in a common page format."""

        file_path = file_path.resolve()
        file_type = file_path.suffix.lower()

        if file_type in {".txt", ".md"}:

            text = file_path.read_text(encoding="utf-8")

            return [{
                "page_number": 1,
                "text": text,
                "file_type": file_type,
            }]

        elif file_type == ".csv":

            rows = self.csv_reader.read(file_path)

            if not rows:
                return []

            headers = list(rows[0].keys())

            lines = [
                " | ".join(headers)
            ]

            for row in rows:
                lines.append(
                    " | ".join(
                        str(row.get(header, ""))
                        for header in headers
                    )
                )

            return [{
                "page_number": 1,
                "text": "\n".join(lines),
                "csv_rows": rows,
            }]

        elif file_type == ".pdf":

            if self.pdf_reader is None:
                raise ValueError(
                    "PDFReader is required to extract PDF pages."
                )

            pdf_data = self.pdf_reader.read(file_path)

            return pdf_data["pages"]

        else:
            raise ValueError(
                f"Unsupported file type: {file_type}"
            )

    def import_folder(
        self,
        folder_path: Path,
        owner_id: str,
    ) -> int:
        """Import supported documents from a folder."""

        if not owner_id:
            raise ValueError("Owner ID is required")

        folder_path = folder_path.resolve()

        if not folder_path.exists():
            raise FileNotFoundError(
                f"Folder does not exist: {folder_path}"
            )

        if not folder_path.is_dir():
            raise NotADirectoryError(
                f"Not a directory: {folder_path}"
            )

        documents = self.repository.list_all()

        existing_hashes = {
            document.sha256 for document in documents
        }

        imported_count = 0

        for file_path in folder_path.rglob("*"):

            try:
                if file_path.is_symlink():
                    print(
                        f"Skipped symbolic link: {file_path.name}"
                    )
                    continue

                if not file_path.is_file():
                    continue

                resolved_path = file_path.resolve()

                try:
                    resolved_path.relative_to(folder_path)
                except ValueError:
                    print(
                        f"Skipped outside file: {file_path.name}"
                    )
                    continue

                file_type = resolved_path.suffix.lower()

                if file_type not in self.SUPPORTED_TYPES:
                    print(
                        f"Unsupported file skipped: {file_path.name}"
                    )
                    continue

                file_hash = self.storage.calculate_hash(
                    resolved_path
                )

                if file_hash in existing_hashes:
                    print(
                        f"Duplicate skipped: {file_path.name}"
                    )
                    continue

                # Validate content.
                if file_type in {".txt", ".md"}:
                    resolved_path.read_text(encoding="utf-8")
                    page_count = None

                elif file_type == ".csv":
                    self.csv_reader.read(resolved_path)
                    page_count = None

                elif file_type == ".pdf":

                    if self.pdf_reader is None:
                        raise ValueError(
                            "PDFReader is required for folder PDF imports."
                        )

                    # Retain synchronous PDF processing for folder imports.
                    pdf_data = self.pdf_reader.read(resolved_path)
                    page_count = pdf_data["page_count"]

                else:
                    page_count = None

                stored_path = self.storage.copy_to_storage(
                    resolved_path,
                    file_hash,
                    owner_id,
                )

                try:
                    document = Document.create(
                        original_name=resolved_path.name,
                        file_type=file_type,
                        sha256=file_hash,
                        size_bytes=resolved_path.stat().st_size,
                        stored_path=str(stored_path),
                        status="completed",
                        page_count=page_count,
                        owner_id=owner_id,
                    )

                    self.repository.add(document)

                except Exception:
                    Path(stored_path).unlink(missing_ok=True)
                    raise

                existing_hashes.add(file_hash)
                imported_count += 1

                print(f"Imported: {file_path.name}")

            except Exception as error:
                print(
                    f"Failed to import {file_path.name} "
                    f"[{type(error).__name__}]: {error}"
                )
                continue

        print(
            f"\nTotal imported documents: {imported_count}"
        )

        return imported_count
