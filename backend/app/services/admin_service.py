"""Admin dashboard: real content statistics, missing assets and user management."""
import math

from pydantic import BaseModel
from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import BadRequest, NotFound
from app.models import Category, PracticeAttempt, Sign, SignAsset, TranslationHistory, User
from app.schemas.vocabulary import VocabPage
from app.services import auth_service
from app.services.vocabulary_service import to_item


class ContentStats(BaseModel):
    total_entries: int
    words: int
    phrases: int
    letters: int
    categories: int
    verified: int
    with_instructions: int
    with_video: int
    with_animation: int
    with_image: int
    with_any_asset: int
    recognition_supported: int
    fingerspelling_letters: int
    missing_any_asset: int
    missing_video: int
    missing_animation: int
    missing_image: int
    lesson_signs: int


class UsageStats(BaseModel):
    users: int
    learners: int
    admins: int
    active_users: int
    practice_attempts: int
    translations_text_to_sign: int
    translations_sign_to_text: int


class AdminStats(BaseModel):
    content: ContentStats
    usage: UsageStats


class AdminUser(BaseModel):
    id: int
    email: str
    username: str
    display_name: str
    role: str
    is_active: bool
    is_verified: bool
    created_at: str


class AdminUserPage(BaseModel):
    items: list[AdminUser]
    total: int
    page: int
    page_size: int
    pages: int


def _has(kind: str):
    return exists().where(SignAsset.sign_id == Sign.id, SignAsset.kind == kind)


def _count(db: Session, *conds) -> int:
    return db.scalar(select(func.count(Sign.id)).where(*conds)) or 0


def content_stats(db: Session) -> ContentStats:
    any_asset = exists().where(SignAsset.sign_id == Sign.id)
    return ContentStats(
        total_entries=_count(db),
        words=_count(db, Sign.kind == "word"),
        phrases=_count(db, Sign.kind == "phrase"),
        letters=_count(db, Sign.kind == "letter"),
        categories=db.scalar(select(func.count(Category.id))) or 0,
        verified=_count(db, Sign.verified.is_(True)),
        with_instructions=_count(db, func.length(func.trim(Sign.how_to)) > 0),
        with_video=_count(db, _has("video")),
        with_animation=_count(db, _has("animation")),
        with_image=_count(db, _has("image")),
        with_any_asset=_count(db, any_asset),
        recognition_supported=_count(db, Sign.recognition_supported.is_(True)),
        fingerspelling_letters=_count(db, Sign.kind == "letter"),
        missing_any_asset=_count(db, ~any_asset),
        missing_video=_count(db, ~_has("video")),
        missing_animation=_count(db, ~_has("animation")),
        missing_image=_count(db, ~_has("image")),
        lesson_signs=_count(db, Sign.lesson_id.is_not(None)),
    )


def stats(db: Session) -> AdminStats:
    users = dict(db.execute(select(User.role, func.count(User.id)).group_by(User.role)).all())
    hist = dict(db.execute(select(TranslationHistory.direction, func.count(TranslationHistory.id)).group_by(TranslationHistory.direction)).all())
    return AdminStats(
        content=content_stats(db),
        usage=UsageStats(
            users=sum(users.values()),
            learners=users.get("learner", 0),
            admins=users.get("admin", 0),
            active_users=db.scalar(select(func.count(User.id)).where(User.is_active.is_(True))) or 0,
            practice_attempts=db.scalar(select(func.count(PracticeAttempt.id))) or 0,
            translations_text_to_sign=hist.get("text_to_sign", 0),
            translations_sign_to_text=hist.get("sign_to_text", 0),
        ),
    )


def missing_assets(db: Session, kind: str | None, page: int, page_size: int) -> VocabPage:
    cond = ~exists().where(SignAsset.sign_id == Sign.id) if kind is None else ~_has(kind)
    total = _count(db, cond)
    rows = db.scalars(
        select(Sign)
        .where(cond)
        .options(selectinload(Sign.assets), selectinload(Sign.category))
        .order_by(Sign.kind == "letter", Sign.gloss)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return VocabPage(items=[to_item(s) for s in rows], total=total, page=page, page_size=page_size, pages=max(1, math.ceil(total / page_size)))


def _user_out(u: User) -> AdminUser:
    return AdminUser(
        id=u.id, email=u.email, username=u.username, display_name=u.display_name, role=u.role,
        is_active=u.is_active, is_verified=u.is_verified, created_at=u.created_at.isoformat(),
    )


def list_users(db: Session, q: str | None, page: int, page_size: int) -> AdminUserPage:
    conds = []
    if q and q.strip():
        like = f"%{q.strip().lower()}%"
        conds.append(or_(func.lower(User.email).like(like), func.lower(User.username).like(like), func.lower(User.display_name).like(like)))
    total = db.scalar(select(func.count(User.id)).where(*conds)) or 0
    rows = db.scalars(select(User).where(*conds).order_by(User.created_at.desc(), User.id.desc()).offset((page - 1) * page_size).limit(page_size))
    return AdminUserPage(items=[_user_out(u) for u in rows], total=total, page=page, page_size=page_size, pages=max(1, math.ceil(total / page_size)))


def update_user(db: Session, admin: User, user_id: int, role: str | None, is_active: bool | None) -> AdminUser:
    user = db.get(User, user_id)
    if user is None:
        raise NotFound("User not found")
    if user.id == admin.id and (role not in (None, "admin") or is_active is False):
        raise BadRequest("You cannot remove your own admin role or deactivate yourself", code="self_change")
    if role is not None:
        user.role = role
    if is_active is not None:
        user.is_active = is_active
        if not is_active:
            auth_service.revoke_all_sessions(db, user.id)
    db.commit()
    return _user_out(user)
