from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AuthError
from app.core.security import decode_access_token
from app.models import User
from app.repositories import users as users_repo

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if creds is None or creds.scheme.lower() != "bearer":
        raise AuthError("Sign in to continue.")
    user_id = decode_access_token(creds.credentials)
    if user_id is None:
        raise AuthError("Your session has expired. Sign in again.")
    user = users_repo.get(db, user_id)
    if user is None or not user.is_active:
        raise AuthError("Your session is no longer valid. Sign in again.")
    return user


def client_ip(request: Request) -> str:
    # Vercel sets this header itself, so it can be trusted there (and only there).
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded and get_settings().on_vercel:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
