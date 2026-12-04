
# This script migrates existing JSON catalogue records into PostgreSQL.

import json
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from document_agent.database import create_database_engine
from document_agent.db_models import DocumentModel
from document_agent.models import Document


CATALOGUE_PATH = Path("data/catalogue.json")


def migrate_catalogue():
    """Migrate documents from JSON catalogue to PostgreSQL."""

    print("\nStarting JSON to PostgreSQL migration...")

    # Step 1: Check whether the JSON catalogue exists
    if not CATALOGUE_PATH.exists():
        print("Error: catalogue.json was not found.")
        return

    # Step 2: Load existing JSON records
    try:
        with CATALOGUE_PATH.open("r", encoding="utf-8") as file:
            records = json.load(file)

    except json.JSONDecodeError as error:
        print(f"Error: Invalid JSON catalogue: {error}")
        return

    if not isinstance(records, list):
        print("Error: Catalogue must contain a list of records.")
        return

    print(f"Found {len(records)} records in JSON catalogue.")

    # Step 3: Create database connection
    engine = create_database_engine()
    SessionLocal = sessionmaker(
        bind=engine,
        expire_on_commit=False
    )

    inserted_count = 0
    skipped_count = 0

    try:
        # Step 4: Start a database transaction
        with SessionLocal.begin() as session:

            # Get existing database records
            existing_records = session.execute(
                select(
                    DocumentModel.id,
                    DocumentModel.sha256
                )
            ).all()

            existing_ids = {
                record.id for record in existing_records
            }

            existing_hashes = {
                record.sha256 for record in existing_records
            }

            # Track duplicates within the JSON file too
            processed_ids = set()
            processed_hashes = set()

            documents_to_insert = []

            # Step 5: Process each JSON record
            for index, record in enumerate(records, start=1):

                try:
                    if not isinstance(record, dict):
                        raise ValueError(
                            "Record must be a JSON object."
                        )

                    record = record.copy()

                    # Normalize file type
                    file_type = str(
                        record.get("file_type", "")
                    ).strip().lower()

                    if not file_type:
                        file_type = Path(
                            record["original_name"]
                        ).suffix.lower()

                    elif not file_type.startswith("."):
                        file_type = f".{file_type}"

                    record["file_type"] = file_type

                    # Convert missing page_count to None
                    record.setdefault("page_count", None)

                    # Step 6: Validate using Document dataclass
                    document = Document(**record)

                    # Convert imported_at into datetime for PostgreSQL
                    imported_at = datetime.fromisoformat(
                        document.imported_at.replace("Z", "+00:00")
                    )

                    # Step 7: Check duplicate IDs
                    if (
                        document.id in existing_ids
                        or document.id in processed_ids
                    ):
                        print(
                            f"Skipping {document.original_name}: "
                            "Duplicate document ID."
                        )
                        skipped_count += 1
                        continue

                    # Step 8: Check duplicate file contents
                    if (
                        document.sha256 in existing_hashes
                        or document.sha256 in processed_hashes
                    ):
                        print(
                            f"Skipping {document.original_name}: "
                            "Duplicate file content."
                        )
                        skipped_count += 1
                        continue

                    # Step 9: Create SQLAlchemy model
                    db_document = DocumentModel(
                        id=document.id,
                        original_name=document.original_name,
                        file_type=document.file_type,
                        sha256=document.sha256,
                        size_bytes=document.size_bytes,
                        stored_path=document.stored_path,
                        status=document.status,
                        imported_at=imported_at,
                        page_count=document.page_count,
                    )

                    documents_to_insert.append(db_document)

                    processed_ids.add(document.id)
                    processed_hashes.add(document.sha256)

                except (ValueError, TypeError, KeyError, AttributeError) as error:
                    print(
                        f"Skipping record {index}: {error}"
                    )
                    skipped_count += 1

            # Step 10: Insert records into PostgreSQL
            if documents_to_insert:
                session.add_all(documents_to_insert)

                # Flush checks database constraints before transaction ends
                session.flush()

                inserted_count = len(documents_to_insert)

        # Transaction commits automatically if no error occurs

        print("\nMigration completed successfully!")
        print("-----------------------------------")
        print(f"Total JSON records : {len(records)}")
        print(f"Inserted records   : {inserted_count}")
        print(f"Skipped records    : {skipped_count}")
        print("-----------------------------------")

    except Exception as error:
        print("\nMigration failed!")
        print(f"Error: {error}")
        print("Database transaction has been rolled back.")

    finally:
        engine.dispose()


if __name__ == "__main__":
    migrate_catalogue()
