# This file handles terminal commands and displays output

import argparse
from pathlib import Path

from document_agent.documents.storage import DocumentStorage
from document_agent.documents.repository import DocumentRepository
from document_agent.documents.importer import DocumentImporter
from document_agent.documents.csv_reader import CSVReader
from document_agent.documents.pdf_reader import PDFReader


class DocumentCLI:

    MAX_PREVIEW_CHARS = 2000
    MAX_CSV_ROWS = 5
    MAX_CSV_COLUMNS = 5

    def __init__(self) -> None:

        self.storage = DocumentStorage(Path("data/storage"))

        # Connect to PostgreSQL repository.
        self.repository = DocumentRepository()

        self.csv_reader = CSVReader()
        self.pdf_reader = PDFReader()

        self.importer = DocumentImporter(
            storage=self.storage,
            repository=self.repository,
            csv_reader=self.csv_reader,
            pdf_reader=self.pdf_reader,
        )

    def create_parser(self) -> argparse.ArgumentParser:
        """Creates the command line argument parser."""

        parser = argparse.ArgumentParser(
            description="Document Manager"
        )

        subparsers = parser.add_subparsers(
            dest="command"
        )

        import_parser = subparsers.add_parser(
            "import",
            help="Import documents from a folder",
        )
        import_parser.add_argument("folder")

        subparsers.add_parser(
            "list",
            help="List imported documents",
        )

        inspect_parser = subparsers.add_parser(
            "inspect",
            help="Inspect a document",
        )
        inspect_parser.add_argument("document_id")

        return parser

    def list_documents(self) -> None:
        """Displays all documents stored in PostgreSQL."""

        documents = self.repository.list_all()

        if not documents:
            print("No documents found.")
            return

        print("\nDOCUMENT CATALOGUE")
        print("-" * 100)

        print(
            f"{'ID':<38} "
            f"{'NAME':<25} "
            f"{'TYPE':<8} "
            f"{'SIZE':<12} "
            f"{'STATUS'}"
        )

        print("-" * 100)

        for document in documents:
            print(
                f"{document.id:<38} "
                f"{document.original_name:<25} "
                f"{document.file_type:<8} "
                f"{document.size_bytes:<12} "
                f"{document.status}"
            )

    def display_csv_preview(self, file_path: Path) -> None:
        """Displays a limited preview of a CSV file."""

        rows = self.csv_reader.read(file_path)

        if not rows:
            print("CSV contains headers but no data rows.")
            return

        columns = list(rows[0].keys())[
            :self.MAX_CSV_COLUMNS
        ]

        preview_rows = rows[:self.MAX_CSV_ROWS]

        print(
            f"\nShowing up to {self.MAX_CSV_ROWS} rows "
            f"and {self.MAX_CSV_COLUMNS} columns:"
        )

        widths = {}

        for column in columns:
            values = [
                str(row[column]) for row in preview_rows
            ]

            widths[column] = max(
                len(column),
                *(len(value) for value in values),
            )

        header = " | ".join(
            column.ljust(widths[column])
            for column in columns
        )

        print(header)
        print("-" * len(header))

        for row in preview_rows:
            print(
                " | ".join(
                    str(row[column]).ljust(widths[column])
                    for column in columns
                )
            )

        if len(rows) > self.MAX_CSV_ROWS:
            print(
                f"\nOnly the first {self.MAX_CSV_ROWS} "
                "rows are displayed."
            )

        if len(rows[0]) > self.MAX_CSV_COLUMNS:
            print(
                f"Only the first {self.MAX_CSV_COLUMNS} "
                "columns are displayed."
            )

    def display_pdf_preview(self, file_path: Path) -> None:
        """Displays a limited, page-wise PDF preview."""

        pdf_data = self.pdf_reader.read(file_path)

        print(f"\nTotal PDF pages: {pdf_data['page_count']}")
        print("\nPDF TEXT PREVIEW")
        print("-" * 50)

        for page in pdf_data["pages"]:

            page_number = page["page_number"]

            print(f"\nPage {page_number}:")

            if page["has_images"]:
                print("No extractable text found.")
                print(
                    f"Image(s) detected: {page['image_count']}. "
                    "Page text is not displayed."
                )
                continue

            if not page["has_text"]:
                print("No extractable text found.")
                continue

            page_text = page["text"]

            preview_text = page_text[
                :self.MAX_PREVIEW_CHARS
            ]

            print(preview_text)

            if len(page_text) > self.MAX_PREVIEW_CHARS:
                print(
                    f"\nPage {page_number} preview limited "
                    f"to {self.MAX_PREVIEW_CHARS} characters."
                )

    def inspect_document(self, document_id: str) -> None:
        """Displays document details and its content preview."""

        # Retrieve document from PostgreSQL using its ID.
        document = self.repository.get_by_id(document_id)

        if document is None:
            print("Document not found.")
            return

        print("\nDOCUMENT DETAILS")
        print("-" * 50)

        print(f"ID: {document.id}")
        print(f"Original name: {document.original_name}")
        print(f"File type: {document.file_type}")
        print(f"SHA-256: {document.sha256}")
        print(f"Size: {document.size_bytes}")
        print(f"Stored path: {document.stored_path}")
        print(f"Status: {document.status}")
        print(f"Imported at: {document.imported_at}")
        print(f"Page count: {document.page_count}")

        file_path = Path(document.stored_path)

        if not file_path.is_file():
            print(
                "\nStored file is missing or is not a valid file."
            )
            return

        file_type = document.file_type.lower()

        if not file_type.startswith("."):
            file_type = "." + file_type

        print("\nDOCUMENT PREVIEW")
        print("-" * 50)

        if file_type == ".csv":
            try:
                self.display_csv_preview(file_path)
            except (OSError, ValueError) as error:
                print(f"Unable to read CSV: {error}")

        elif file_type == ".pdf":
            try:
                self.display_pdf_preview(file_path)
            except Exception as error:
                print(f"Unable to read PDF: {error}")

        elif file_type in {".txt", ".md"}:
            try:
                text = file_path.read_text(
                    encoding="utf-8",
                    errors="replace",
                )

                print(text[:self.MAX_PREVIEW_CHARS])

                if len(text) > self.MAX_PREVIEW_CHARS:
                    print(
                        f"\nPreview limited to "
                        f"{self.MAX_PREVIEW_CHARS} characters."
                    )

            except OSError as error:
                print(f"Unable to read document: {error}")

        else:
            print(
                "Preview is not supported for this file type."
            )

    def interactive_menu(self) -> None:
        """Displays the interactive Document Manager menu."""

        while True:

            print("\n" + "=" * 40)
            print("        Document Manager")
            print("=" * 40)

            print("\n1. Import Documents")
            print("2. List Documents")
            print("3. Inspect Document")
            print("4. Exit")

            choice = input(
                "\nEnter your choice (1-4): "
            ).strip()

            if choice == "1":

                folder = input(
                    "\nEnter folder path to import: "
                ).strip()

                if not folder:
                    print("Folder path cannot be empty.")
                    continue

                try:
                    self.importer.import_folder(Path(folder))

                except (OSError, ValueError) as error:
                    print(f"Import failed: {error}")

            elif choice == "2":

                try:
                    self.list_documents()

                except Exception as error:
                    print(f"Unable to list documents: {error}")

            elif choice == "3":

                document_id = input(
                    "\nEnter document ID: "
                ).strip()

                if not document_id:
                    print("Document ID cannot be empty.")
                    continue

                try:
                    self.inspect_document(document_id)

                except Exception as error:
                    print(f"Unable to inspect document: {error}")

            elif choice == "4":
                print(
                    "\nExiting Document Manager. Goodbye!"
                )
                break

            else:
                print(
                    "\nInvalid choice. Please enter 1, 2, 3 or 4."
                )

    def run(self) -> None:
        """Runs command-line mode or interactive mode."""

        try:
            parser = self.create_parser()
            args = parser.parse_args()

            if args.command == "import":
                self.importer.import_folder(
                    Path(args.folder)
                )

            elif args.command == "list":
                self.list_documents()

            elif args.command == "inspect":
                self.inspect_document(args.document_id)

            else:
                self.interactive_menu()

        finally:
            # Always close the database engine.
            self.repository.close()


def main() -> None:
    application = DocumentCLI()
    application.run()
