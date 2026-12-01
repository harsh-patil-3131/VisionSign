"""VisionSign 2.0 learner APIs: vocabulary, categories, text-to-sign, fingerspelling, favourites, history, phrases."""
from typing import Literal

from fastapi import APIRouter, Query, status

from app.core.deps import DB, CurrentUser
from app.schemas.auth import MessageOut
from app.schemas.communication import HistoryPage, PhraseIn, PhraseOut, TextToSignRequest
from app.schemas.vocabulary import CategoryOut, VocabDetail, VocabItem, VocabPage
from app.services import communication_service, translation_service, vocabulary_service

router = APIRouter(prefix="/api", tags=["Vocabulary & Communication"])


@router.get("/categories", response_model=list[CategoryOut])
def categories(user: CurrentUser, db: DB):
    return vocabulary_service.list_categories(db)


@router.get("/categories/{slug}", response_model=CategoryOut)
def category(slug: str, user: CurrentUser, db: DB):
    return vocabulary_service.get_category(db, slug)


@router.get("/vocabulary", response_model=VocabPage)
def vocabulary(
    user: CurrentUser,
    db: DB,
    q: str | None = Query(default=None, max_length=60, description="Search gloss, label, aliases and meaning"),
    category: str | None = Query(default=None, max_length=60, description="Category slug"),
    kind: Literal["word", "phrase", "letter"] | None = None,
    has_video: bool | None = None,
    has_animation: bool | None = None,
    has_image: bool | None = None,
    verified: bool | None = None,
    recognition: bool | None = Query(default=None, description="Only signs supported by the camera recogniser"),
    favorites: bool = False,
    page: int = Query(default=1, ge=1, le=10_000),
    page_size: int = Query(default=24, ge=1, le=100),
):
    """Paginated dictionary search with filters."""
    return vocabulary_service.search(
        db, user.id, q=q, category=category, kind=kind, has_video=has_video, has_animation=has_animation,
        has_image=has_image, verified=verified, recognition=recognition, favorites_only=favorites,
        page=page, page_size=page_size,
    )


@router.get("/vocabulary/{sign_id}", response_model=VocabDetail)
def vocabulary_detail(sign_id: int, user: CurrentUser, db: DB):
    return vocabulary_service.detail(db, user.id, sign_id)


@router.post("/translate/text-to-sign")
def text_to_sign(body: TextToSignRequest, user: CurrentUser, db: DB) -> dict:
    """English text -> sequence of signs (with media) and fingerspelled words. Saved to history unless save=false."""
    return translation_service.text_to_sign(db, user.id, body.text, save=body.save, source=body.source)


@router.get("/fingerspell")
def fingerspell(user: CurrentUser, db: DB, text: str = Query(min_length=1, max_length=60)) -> list[dict]:
    """Letters A-Z of a word with their handshape descriptions."""
    return translation_service.fingerspell_text(db, user.id, text)


@router.get("/favorites", response_model=list[VocabItem])
def favorites(user: CurrentUser, db: DB):
    return communication_service.list_favorites(db, user.id)


@router.put("/favorites/{sign_id}", response_model=MessageOut)
def add_favorite(sign_id: int, user: CurrentUser, db: DB):
    communication_service.add_favorite(db, user.id, sign_id)
    return MessageOut(message="Added to favourites")


@router.delete("/favorites/{sign_id}", response_model=MessageOut)
def remove_favorite(sign_id: int, user: CurrentUser, db: DB):
    communication_service.remove_favorite(db, user.id, sign_id)
    return MessageOut(message="Removed from favourites")


@router.get("/history", response_model=HistoryPage)
def history(
    user: CurrentUser,
    db: DB,
    direction: Literal["text_to_sign", "sign_to_text"] | None = None,
    q: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1, le=10_000),
    page_size: int = Query(default=20, ge=1, le=100),
):
    return communication_service.list_history(db, user.id, direction, q, page, page_size)


@router.delete("/history/{history_id}", response_model=MessageOut)
def delete_history(history_id: int, user: CurrentUser, db: DB):
    communication_service.delete_history(db, user.id, history_id)
    return MessageOut(message="Deleted")


@router.delete("/history", response_model=MessageOut)
def clear_history(user: CurrentUser, db: DB):
    n = communication_service.clear_history(db, user.id)
    return MessageOut(message=f"Deleted {n} entries")


@router.get("/phrases", response_model=list[PhraseOut])
def phrases(user: CurrentUser, db: DB):
    return communication_service.list_phrases(db, user.id)


@router.post("/phrases", response_model=PhraseOut, status_code=status.HTTP_201_CREATED)
def add_phrase(body: PhraseIn, user: CurrentUser, db: DB):
    return communication_service.add_phrase(db, user.id, body.text)


@router.delete("/phrases/{phrase_id}", response_model=MessageOut)
def delete_phrase(phrase_id: int, user: CurrentUser, db: DB):
    communication_service.delete_phrase(db, user.id, phrase_id)
    return MessageOut(message="Deleted")
