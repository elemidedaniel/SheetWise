from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_user
from app.core.database import get_db
from app.core.errors import AppError, AuthError, ConflictError
from app.core.rate_limit import limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User
from app.repositories import users as users_repo
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UpdateProfileRequest,
    UserOut,
)
from app.services import storage

router = APIRouter(prefix="/auth", tags=["auth"])


def _token(user: User) -> TokenResponse:
    token, expires = create_access_token(user.id)
    return TokenResponse(access_token=token, expires_in=expires, user=UserOut.model_validate(user))


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    limiter.check(f"register:{client_ip(request)}", 10)
    if users_repo.get_by_email(db, body.email):
        raise ConflictError("An account with this email already exists.", code="email_taken")
    user = users_repo.create(db, email=body.email, full_name=body.full_name, hashed_password=hash_password(body.password))
    return _token(user)


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
    limiter.check(f"login:{client_ip(request)}", 20)
    user = users_repo.get_by_email(db, body.email)
    if user is None or not verify_password(body.password, user.hashed_password):
        raise AuthError("Email or password is incorrect.", code="invalid_credentials")
    return _token(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(_user: User = Depends(get_current_user)):
    # Tokens are stateless; the client discards its copy. This endpoint exists so the
    # frontend has one place to call, and a token blocklist can be added here later.
    return None


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=UserOut)
def update_me(body: UpdateProfileRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user.full_name = body.full_name.strip()
    db.commit()
    db.refresh(user)
    return user


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(body: ChangePasswordRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.hashed_password):
        raise AppError("Your current password is incorrect.", code="invalid_password")
    user.hashed_password = hash_password(body.new_password)
    db.commit()
    return None


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user_id = user.id
    db.delete(user)
    db.commit()
    storage.delete_user_dir(user_id)
    return None
