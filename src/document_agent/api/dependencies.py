#This file manages database sessions
from collections.abc import Generator
from sqlalchemy.orm import Session, sessionmaker
from document_agent.database import create_database_engine

#database engine for api
engine = create_database_engine()

SessionLocal = sessionmaker(            #session maker - creates a factory for db sessions
    bind=engine,                        #SessionLocal -  creates an individual db session
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)

def get_db() ->Generator[Session,None,None]:
    """Provides one database session for each API request"""
    db=SessionLocal()
    try:
        yield db                       #Gives the session to API route
    finally:
        db.close()                     #Closes session after request finishes

