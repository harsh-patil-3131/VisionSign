from fastapi import APIRouter, Query

from app.core.deps import DB, CurrentUser
from app.schemas.learning import LessonDetail, SignListItem, UnitOut
from app.services import learning_service

router = APIRouter(prefix="/api", tags=["Learning & Dictionary"])


@router.get("/units", response_model=list[UnitOut])
def units(user: CurrentUser, db: DB):
    """Learning roadmap: units with lessons and their state (locked / available / in_progress / completed)."""
    return learning_service.roadmap(db, user.id)


@router.get("/lessons/{lesson_id}", response_model=LessonDetail)
def lesson(lesson_id: int, user: CurrentUser, db: DB):
    return learning_service.lesson_detail(db, user.id, lesson_id)


@router.post("/lessons/{lesson_id}/start", response_model=LessonDetail)
def start_lesson(lesson_id: int, user: CurrentUser, db: DB):
    """Move an available lesson to in_progress. Locked lessons return 403."""
    return learning_service.start_lesson(db, user.id, lesson_id)


@router.get("/signs", response_model=list[SignListItem])
def signs(
    user: CurrentUser,
    db: DB,
    q: str | None = Query(default=None, max_length=60, description="Search sign, gloss or meaning"),
    unit_id: int | None = None,
):
    return learning_service.search_signs(db, q, unit_id)


@router.get("/signs/{sign_id}", response_model=SignListItem)
def sign(sign_id: int, user: CurrentUser, db: DB):
    return learning_service.get_sign(db, sign_id)
