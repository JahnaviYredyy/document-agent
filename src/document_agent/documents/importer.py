
from pathlib import Path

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
        pdf_reader: PDFReader,
    ):
        self.storage = storage
        self.repository = repository
        self.csv_reader = csv_reader
        self.pdf_reader = pdf_reader
    
    def import_file(
        self,
        file_path:Path,
        owner_id: str | None = None
    )->Document:

        """Import one document and retunr its document record"""

        file_path = file_path.resolve()
        if not file_path.exists() or not file_path.is_file():
            raise FileNotFoundError(
                f"File does not exist:{file_path}"
            )
        file_type=file_path.suffix.lower()
        if file_type not in self.SUPPORTED_TYPES:
            raise ValueError(
                f"Unsupported file tye:{file_type}"
            )
        file_hash = self.storage.calculate_hash(file_path)
        existing_document = self.repository.get_by_sha256(
            file_hash
        )
        if existing_document is not None:
            raise FileExistsError(
                f"Duplicate Document:{file_path.name}"
            )
        page_count=None

        if file_type in {".txt",".md"}:
            file_path.read_text(encoding="utf-8")
        elif file_type == ".csv":
            self.csv_reader.read(file_path)
        elif file_type ==".pdf":
            pdf_data = self.pdf_reader.read(file_path)
            page_count=pdf_data["page_count"]
        stored_path = self.storage.copy_to_storage(
            file_path,
            file_hash,
        )
        try:
            document=Document.create(
                original_name=file_path.name,
                file_type=file_type,
                sha256=file_hash,
                size_bytes=file_path.stat().st_size,
                stored_path=str(stored_path),
                status="Success",
                page_count=page_count,
                owner_id=owner_id,
            )
            self.repository.add(document)
        except Exception:
            Path(stored_path).unlink(missing_ok=True)
            raise
        return document

    def extract_pages(self,file_path:Path)->list[dict]:
        """extract docs content in a common page format for the RAG processing pipeline"""

        file_path = file_path.resolve()
        file_type = file_path.suffix.lower()

        if file_type in {".txt",".md"}:
            text = file_path.read_text(encoding="utf-8")

            return[{
                "page_number":1,
                "text":text
            }]
        
        elif file_type == ".csv":
            rows = self.csv_reader.read(file_path)

            if not rows:
                return[]
            headers = list(rows[0].keys())

            lines=[
                " | ".join(headers)
            ]

            for row in rows:
                lines.append(
                    " | ".join(
                        str(row.get(header,""))
                        for header in headers 
                    )
                )
            return[{
                "page_number":1,
                "text":"\n".join(lines)
            }]

        elif file_type ==".pdf":
            pdf_data = self.pdf_reader.read(file_path)
            return pdf_data["pages"]
        else:
            raise ValueError(
                f"unsupported file type:{file_type}"
            )

    def import_folder(self, folder_path: Path) -> int:

        folder_path = folder_path.resolve()

        if not folder_path.exists():
            raise FileNotFoundError(
                f"Folder does not exist: {folder_path}"
            )

        if not folder_path.is_dir():
            raise NotADirectoryError(
                f"Not a directory: {folder_path}"
            )

        # Get existing documents from PostgreSQL.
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

                # Calculate SHA-256 hash.
                file_hash = self.storage.calculate_hash(
                    resolved_path
                )

                # Check for duplicate documents.
                if file_hash in existing_hashes:
                    print(
                        f"Duplicate skipped: {file_path.name}"
                    )
                    continue

                page_count = None

                # Validate text and Markdown files.
                if file_type in {".txt", ".md"}:
                    resolved_path.read_text(encoding="utf-8")

                # Validate CSV files.
                elif file_type == ".csv":
                    self.csv_reader.read(resolved_path)

                # Read PDF information.
                elif file_type == ".pdf":
                    pdf_data = self.pdf_reader.read(
                        resolved_path
                    )

                    page_count = pdf_data["page_count"]

                    for page in pdf_data["pages"]:

                        if not page["has_text"]:
                            print(
                                f"Page {page['page_number']} of "
                                f"{file_path.name}: "
                                "No extractable text found."
                            )

                        if page["has_images"]:
                            print(
                                f"Page {page['page_number']} of "
                                f"{file_path.name} contains "
                                f"{page['image_count']} image(s). "
                                "Text inside images may require OCR."
                            )

                # Copy actual file to managed storage.
                stored_path = self.storage.copy_to_storage(
                    resolved_path,
                    file_hash,
                )

                # Create document object.
                document = Document.create(
                    original_name=resolved_path.name,
                    file_type=file_type,
                    sha256=file_hash,
                    size_bytes=resolved_path.stat().st_size,
                    stored_path=str(stored_path),
                    status="success",
                    page_count=page_count,
                )

                # Save metadata in PostgreSQL.
                self.repository.add(document)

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
