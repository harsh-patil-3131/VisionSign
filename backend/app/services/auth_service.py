"""Authentication business logic (FR1): register, login, refresh rotation, logout, verification, reset."""
import logging
from datetime import timedelta

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import BadRequest, Conflict, Unauthorized
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.core.timeutil import utcnow
from app.models import AuthToken, RefreshToken, User, UserStats
from app.schemas.auth import RegisterRequest, TokenPair
from app.services import email as email_service

log = logging.getLogger("visionsign.auth")

PURPOSE_VERIFY = "verify_email"
PURPOSE_RESET = "reset_password"


def issue_tokens(db: Session, user: User) -> TokenPair:
    access, expires_in = create_access_token(user.id)
    raw_refresh = generate_opaque_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(raw_refresh),
            expires_at=utcnow() + timedelta(days=get_settings().refresh_token_expire_days),
        )
    )
    db.commit()
    return TokenPair(access_token=access, refresh_token=raw_refresh, expires_in=expires_in)


def _create_one_time_token(db: Session, user: User, purpose: str, ttl: timedelta) -> str:
    raw = generate_opaque_token()
    db.add(AuthToken(user_id=user.id, purpose=purpose, token_hash=hash_token(raw), expires_at=utcnow() + ttl))
    db.commit()
    return raw


def _consume_one_time_token(db: Session, raw: str, purpose: str) -> User:
    tok = db.scalar(select(AuthToken).where(AuthToken.token_hash == hash_token(raw), AuthToken.purpose == purpose))
    if tok is None or tok.used_at is not None or tok.expires_at < utcnow():
        raise BadRequest("This link is invalid or has expired", code="invalid_token")
    tok.used_at = utcnow()
    user = db.get(User, tok.user_id)
    if user is None or not user.is_active:
        raise BadRequest("This link is invalid or has expired", code="invalid_token")
    return user


def register(db: Session, data: RegisterRequest) -> tuple[User, TokenPair]:
    email = data.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise Conflict("An account with this email already exists")
    if db.scalar(select(User.id).where(User.username == data.username)):
        raise Conflict("This username is already taken")
    user = User(
        email=email,
        username=data.username,
        display_name=data.display_name,
        password_hash=hash_password(data.password),
    )
    user.stats = UserStats()
    db.add(user)
    db.commit()
    db.refresh(user)
    request_verification(db, user)
    return user, issue_tokens(db, user)


def authenticate(db: Session, identifier: str, password: str) -> User:
    ident = identifier.strip().lower()
    user = db.scalar(select(User).where(or_(User.email == ident, User.username == ident)))
    # Same message for unknown user and wrong password (no account enumeration)
    if user is None or not verify_password(password, user.password_hash):
        raise Unauthorized("Incorrect email/username or password")
    if not user.is_active:
        raise Unauthorized("This account is disabled")
    return user


def refresh(db: Session, raw_refresh: str) -> tuple[User, TokenPair]:
    tok = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_refresh)))
    if tok is None:
        raise Unauthorized("Invalid refresh token")
    if tok.revoked:
        # Re-use of a rotated token: assume theft and end every session of this user.
        db.execute(update(RefreshToken).where(RefreshToken.user_id == tok.user_id).values(revoked=True))
        db.commit()
        log.warning("Refresh token reuse detected for user %s; all sessions revoked", tok.user_id)
        raise Unauthorized("Session expired, please log in again")
    if tok.expires_at < utcnow():
        raise Unauthorized("Session expired, please log in again")
    user = db.get(User, tok.user_id)
    if user is None or not user.is_active:
        raise Unauthorized("Invalid refresh token")
    tok.revoked = True  # rotation
    db.commit()
    return user, issue_tokens(db, user)


def logout(db: Session, raw_refresh: str) -> None:
    tok = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_refresh)))
    if tok is not None and not tok.revoked:
        tok.revoked = True
        db.commit()


def revoke_all_sessions(db: Session, user_id: int) -> None:
    db.execute(update(RefreshToken).where(RefreshToken.user_id == user_id).values(revoked=True))
    db.commit()


def request_verification(db: Session, user: User) -> None:
    if user.is_verified:
        return
    raw = _create_one_time_token(db, user, PURPOSE_VERIFY, timedelta(hours=get_settings().email_token_expire_hours))
    email_service.send_verification_email(user.email, raw)


def confirm_verification(db: Session, raw: str) -> User:
    user = _consume_one_time_token(db, raw, PURPOSE_VERIFY)
    user.is_verified = True
    db.commit()
    return user


def forgot_password(db: Session, email: str) -> None:
    user = db.scalar(select(User).where(User.email == email.lower()))
    if user is None or not user.is_active:
        return  # do not reveal whether the email exists
    raw = _create_one_time_token(db, user, PURPOSE_RESET, timedelta(minutes=get_settings().reset_token_expire_minutes))
    email_service.send_password_reset_email(user.email, raw)


def reset_password(db: Session, raw: str, new_password: str) -> None:
    user = _consume_one_time_token(db, raw, PURPOSE_RESET)
    user.password_hash = hash_password(new_password)
    db.commit()
    revoke_all_sessions(db, user.id)


def change_password(db: Session, user: User, current: str, new: str) -> None:
    if not verify_password(current, user.password_hash):
        raise BadRequest("Current password is incorrect", code="wrong_password")
    user.password_hash = hash_password(new)
    db.commit()
    revoke_all_sessions(db, user.id)
