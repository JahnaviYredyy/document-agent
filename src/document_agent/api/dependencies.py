
# This file manages database sessions and authentication

from collections.abc import Generator

from sqlalchemy.orm import Session, sessionmaker
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
import jwt

from document_agent.database.database import create_database_engine
from document_agent.auth.security import decode_access_token
from document_agent.repositories.user_repository import UserRepository


# Database engine for API
engine = create_database_engine()

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """Provides one database session for each API request."""

    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


# Extracts JWT from the Authorization: Bearer header
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/auth/login"
)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):
    """Validate JWT and return the authenticated user."""

    try:
        payload = decode_access_token(token)

        # Extract user ID from JWT payload
        user_id = payload.get("sub")

        if not user_id:
            raise HTTPException(
                status_code=401,
                detail="Invalid authentication token."
            )

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    # Retrieve user from PostgreSQL
    user_repository = UserRepository(db)
    user = user_repository.get_by_id(user_id)

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="User not found.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    return user
