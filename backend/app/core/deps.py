"""FastAPI dependencies: database session and the authenticated user."""
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import Forbidden, Unauthorized
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import User

bearer = HTTPBearer(auto_error=False)

DB = Annotated[Session, Depends(get_db)]


def user_from_token(db: Session, token: str | None) -> User | None:
    if not token:
        return None
    user_id = decode_access_token(token)
    if user_id is None:
        return None
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        return None
    return user


def get_current_user(
    db: DB, creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> User:
    user = user_from_token(db, creds.credentials if creds else None)
    if user is None:
        raise Unauthorized("Not authenticated or session expired")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_admin_user(user: CurrentUser) -> User:
    """Role-based authorisation: only users with role 'admin' (403 otherwise)."""
    if user.role != "admin":
        raise Forbidden("Administrator access required", code="admin_required")
    return user


AdminUser = Annotated[User, Depends(get_admin_user)]
