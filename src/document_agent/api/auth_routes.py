
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from document_agent.api.dependencies import get_db
from document_agent.api.schemas.auth import UserRegister, UserResponse, UserLogin
from document_agent.database.db_models import UserModel
from document_agent.repositories.user_repository import UserRepository
from document_agent.auth.security import hash_password, verify_password, create_access_token
from fastapi.security import OAuth2PasswordRequestForm


router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_user(
    user_data: UserRegister,
    db: Session = Depends(get_db),
):
    user_repository = UserRepository(db)

    # Check whether the email is already registered.
    existing_user = user_repository.get_by_email(user_data.email)

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered.",
        )

    # Hash the password before storing it.
    new_user = UserModel(
        id=str(uuid4()),
        email=str(user_data.email),
        hashed_password=hash_password(user_data.password),
    )

    created_user = user_repository.create(new_user)

    return created_user


@router.post("/login")
def login_user(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user_repository = UserRepository(db)

    # Find the user using their email.
    user = user_repository.get_by_email(form_data.username)

    # Check whether the user exists.
    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    # Verify the entered password against the stored hash.
    if not verify_password(
       form_data.password,
        user.hashed_password,
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    access_token = create_access_token(user.id)

    return {
        "message": "Login successful.",
        "access_token":access_token,
        "token_type":"bearer",
        "user_id": user.id,
        "email": user.email,
    }

