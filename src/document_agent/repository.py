#This file communicates with database

from sqlalchemy import select 
from sqlalchemy.orm import sessionmaker
from datetime import datetime
from document_agent.database import create_database_engine
from document_agent.db_models import DocumentModel
from document_agent.models import Document

class DocumentRepository:
    """Handles database operations for document"""

    def __init__(self):
        self.engine = create_database_engine()
        self.SessionLocal = sessionmaker(
            bind=self.engine,
            expire_on_commit=False,
        )

    def add(self,document:Document) ->None:
        """insert a document into the database"""
        database_document=DocumentModel(
            id=document.id,
            original_name=document.original_name,
            file_type=document.file_type,
            sha256=document.sha256,
            size_bytes=document.size_bytes,
            stored_path=document.stored_path,
            status=document.status,
            imported_at=datetime.fromisoformat(document.imported_at),
            page_count=document.page_count,
        )
        with self.SessionLocal.begin() as session:
            session.add(database_document)
    
    def get_by_id(self,document_id:str):
        """find a document using its id"""
        with self.SessionLocal()as session:
            return session.get(DocumentModel,document_id)

    def get_by_sha256(self,file_hash:str):
        """find a document using its sha 256 hash"""
        with self.SessionLocal()as session:
            statement=select(DocumentModel).where(
                DocumentModel.sha256 == file_hash
            )
            return session.scalar(statement)

    def list_all(self):
        """Retrieve all documents""" 
        with self.SessionLocal()as session:                #sessionlocal will create a db session
            statement = select(DocumentModel).order_by(
                DocumentModel.imported_at.desc()
            )
            return list(session.scalars(statement).all())  #scalar will execute the query and returns the result

    def close(self)->None:
        """close the database engine"""
        self.engine.dispose()