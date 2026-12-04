
import pytest

from sqlalchemy.orm import sessionmaker

from document_agent.db_models import DocumentModel


def test_transaction_rollback(test_engine):

    SessionLocal = sessionmaker(bind=test_engine)

    test_id = "rollback-test-document"

    with pytest.raises(ValueError):

        with SessionLocal.begin() as session:

            document = DocumentModel(
                id=test_id,
                original_name="rollback_test.txt",
                file_type=".txt",
                sha256="c" * 64,
                size_bytes=100,
                stored_path="data/storage/rollback_test.txt",
                status="Imported",
                page_count=None,
                imported_at=__import__("datetime").datetime.now(
                    __import__("datetime").timezone.utc
                ),
            )

            session.add(document)

            # Deliberately generate an error
            raise ValueError("Testing transaction rollback")

    # Verify that the document was not saved
    with SessionLocal() as session:

        result = session.get(DocumentModel, test_id)

        assert result is None
