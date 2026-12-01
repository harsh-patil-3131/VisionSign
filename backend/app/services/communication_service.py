"""Favourites, translation history and quick phrases (VisionSign 2.0)."""
import math

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import BadRequest, NotFound
from app.db.upsert import insert_ignore
from app.models import Favorite, QuickPhrase, Sign, TranslationHistory
from app.schemas.communication import HistoryOut, HistoryPage, PhraseOut
from app.schemas.vocabulary import VocabItem
from app.services.vocabulary_service import load_sign, to_item

MAX_PHRASES_PER_USER = 50

DEFAULT_PHRASES = [
    "Hello, nice to meet you",
    "Thank you",
    "Please wait",
    "I need help",
    "Where is the bathroom?",
    "I don't understand",
    "Can you write it down?",
    "Good morning",
    "See you later",
]


# ---------------------------------------------------------------- favourites
def list_favorites(db: Session, user_id: int) -> list[VocabItem]:
    rows = db.scalars(
        select(Sign)
        .join(Favorite, Favorite.sign_id == Sign.id)
        .where(Favorite.user_id == user_id)
        .options(selectinload(Sign.assets), selectinload(Sign.category))
        .order_by(Favorite.created_at.desc(), Favorite.id.desc())
    )
    return [to_item(s, favorites={s.id}) for s in rows]


def add_favorite(db: Session, user_id: int, sign_id: int) -> None:
    load_sign(db, sign_id)  # 404 if missing
    insert_ignore(db, Favorite, [{"user_id": user_id, "sign_id": sign_id}])  # idempotent
    db.commit()


def remove_favorite(db: Session, user_id: int, sign_id: int) -> None:
    db.execute(delete(Favorite).where(Favorite.user_id == user_id, Favorite.sign_id == sign_id))
    db.commit()


# ---------------------------------------------------------------- history
def _history_out(h: TranslationHistory) -> HistoryOut:
    return HistoryOut(
        id=h.id,
        direction=h.direction,
        input_text=h.input_text,
        output_text=h.output_text,
        details=h.details or {},
        created_at=h.created_at,
    )


def list_history(db: Session, user_id: int, direction: str | None, q: str | None, page: int, page_size: int) -> HistoryPage:
    conds = [TranslationHistory.user_id == user_id]
    if direction:
        conds.append(TranslationHistory.direction == direction)
    if q and q.strip():
        like = f"%{q.strip().lower()}%"
        conds.append(or_(func.lower(TranslationHistory.input_text).like(like), func.lower(TranslationHistory.output_text).like(like)))
    total = db.scalar(select(func.count(TranslationHistory.id)).where(*conds)) or 0
    rows = db.scalars(
        select(TranslationHistory)
        .where(*conds)
        .order_by(TranslationHistory.created_at.desc(), TranslationHistory.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return HistoryPage(items=[_history_out(h) for h in rows], total=total, page=page, page_size=page_size, pages=max(1, math.ceil(total / page_size)))


def record_sign_to_text(db: Session, user_id: int, signs: list[str], text: str, model: str, fallback: bool) -> None:
    db.add(
        TranslationHistory(
            user_id=user_id,
            direction="sign_to_text",
            input_text=" ".join(signs),
            output_text=text,
            details={"model": model, "fallback": fallback},
        )
    )
    db.commit()


def delete_history(db: Session, user_id: int, history_id: int) -> None:
    h = db.get(TranslationHistory, history_id)
    if h is None or h.user_id != user_id:
        raise NotFound("History entry not found")
    db.delete(h)
    db.commit()


def clear_history(db: Session, user_id: int) -> int:
    n = db.execute(delete(TranslationHistory).where(TranslationHistory.user_id == user_id)).rowcount
    db.commit()
    return n or 0


# ---------------------------------------------------------------- quick phrases
def list_phrases(db: Session, user_id: int) -> list[PhraseOut]:
    rows = db.scalars(
        select(QuickPhrase)
        .where(or_(QuickPhrase.user_id.is_(None), QuickPhrase.user_id == user_id))
        .order_by(QuickPhrase.user_id.is_not(None), QuickPhrase.order, QuickPhrase.id)
    )
    return [PhraseOut(id=p.id, text=p.text, is_default=p.user_id is None) for p in rows]


def add_phrase(db: Session, user_id: int, text: str) -> PhraseOut:
    text = " ".join(text.split())
    count = db.scalar(select(func.count(QuickPhrase.id)).where(QuickPhrase.user_id == user_id)) or 0
    if count >= MAX_PHRASES_PER_USER:
        raise BadRequest(f"You can save up to {MAX_PHRASES_PER_USER} phrases", code="too_many_phrases")
    p = QuickPhrase(user_id=user_id, text=text, order=count + 1)
    db.add(p)
    db.commit()
    return PhraseOut(id=p.id, text=p.text, is_default=False)


def delete_phrase(db: Session, user_id: int, phrase_id: int) -> None:
    p = db.get(QuickPhrase, phrase_id)
    if p is None or p.user_id != user_id:  # default phrases (user_id NULL) cannot be deleted by learners
        raise NotFound("Phrase not found")
    db.delete(p)
    db.commit()


def seed_default_phrases(db: Session) -> None:
    if db.scalar(select(func.count(QuickPhrase.id)).where(QuickPhrase.user_id.is_(None))):
        return
    for i, text in enumerate(DEFAULT_PHRASES, start=1):
        db.add(QuickPhrase(user_id=None, text=text, order=i))
    db.commit()
