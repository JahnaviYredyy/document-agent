import pytest
from sqlalchemy import delete 
from document_agent.database import create_database_engine
from document_agent.db_models import Base,DocumentModel
from document_agent.repository import DocumentRepository

TEST_DATABASE_NAME = "document_manager_test"

@pytest.fixture
def test_engine(monkeypatch):
    """Create an isolated connection to the testing database"""
    monkeypatch.setenv("DB_NAME", TEST_DATABASE_NAME)
    engine=create_database_engine()

    if engine.url.database!=TEST_DATABASE_NAME:
        engine.dispose()
        raise RuntimeError(
            """Tests must run only against document_manager_test."""
        )
    Base.metadata.create_all(engine)
    with engine.begin()as connection:
        connection.execute(delete(DocumentModel))
    yield engine
    with engine.begin() as connection:
        connection.execute(delete(DocumentModel))
    engine.dispose()
@pytest.fixture
def repository(test_engine):
    """Provide a repository connected to the testing database"""
    repo=DocumentRepository()
    yield repo
    repo.close()
