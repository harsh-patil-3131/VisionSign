"""Learning roadmap (FR2), lesson states (Figure 4.2), dictionary (FR6) and practice results (FR3)."""
from dataclasses import dataclass

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import Forbidden, NotFound
from app.core.timeutil import local_today, utcnow
from app.db.upsert import insert_ignore
from app.models import Lesson, PracticeAttempt, Sign, Unit, UserProgress
from app.schemas.learning import LessonDetail, LessonSummary, SignListItem, SignOut, UnitOut
from app.services import gamification
from app.services.gamification import XP_PER_CORRECT_SIGN, RewardSummary


def load_units(db: Session) -> list[Unit]:
    stmt = select(Unit).options(selectinload(Unit.lessons).selectinload(Lesson.signs)).order_by(Unit.order)
    return list(db.scalars(stmt))


def ordered_lessons(units: list[Unit]) -> list[Lesson]:
    return [lesson for unit in units for lesson in unit.lessons]


def progress_map(db: Session, user_id: int) -> dict[int, UserProgress]:
    return {p.lesson_id: p for p in db.scalars(select(UserProgress).where(UserProgress.user_id == user_id))}


def compute_states(lessons: list[Lesson], progress: dict[int, UserProgress]) -> dict[int, str]:
    """locked -> available (previous lesson done) -> in_progress (started) -> completed."""
    states: dict[int, str] = {}
    prev_done = True  # the first lesson is always available
    for lesson in lessons:
        p = progress.get(lesson.id)
        if p is not None and p.status == "completed":
            states[lesson.id] = "completed"
        elif not prev_done:
            states[lesson.id] = "locked"
        elif p is not None and p.status == "in_progress":
            states[lesson.id] = "in_progress"
        else:
            states[lesson.id] = "available"
        prev_done = states[lesson.id] == "completed"
    return states


def _summary(lesson: Lesson, state: str) -> LessonSummary:
    return LessonSummary(
        id=lesson.id,
        unit_id=lesson.unit_id,
        order=lesson.order,
        title=lesson.title,
        description=lesson.description,
        xp_reward=lesson.xp_reward,
        state=state,
        sign_labels=[s.label for s in lesson.signs],
    )


def roadmap(db: Session, user_id: int) -> list[UnitOut]:
    units = load_units(db)
    states = compute_states(ordered_lessons(units), progress_map(db, user_id))
    out = []
    for unit in units:
        lessons = [_summary(lesson, states[lesson.id]) for lesson in unit.lessons]
        done = sum(1 for lesson in lessons if lesson.state == "completed")
        total = len(lessons)
        if total and done == total:
            unit_state = "completed"
        elif lessons and lessons[0].state == "locked":
            unit_state = "locked"
        elif any(lesson.state in ("in_progress", "completed") for lesson in lessons):
            unit_state = "in_progress"
        else:
            unit_state = "available"
        out.append(
            UnitOut(
                id=unit.id,
                order=unit.order,
                title=unit.title,
                description=unit.description,
                lessons=lessons,
                completed_lessons=done,
                total_lessons=total,
                progress_percent=round(100 * done / total) if total else 0,
                state=unit_state,
            )
        )
    return out


def lesson_detail(db: Session, user_id: int, lesson_id: int) -> LessonDetail:
    units = load_units(db)
    lessons = ordered_lessons(units)
    idx = next((i for i, lesson in enumerate(lessons) if lesson.id == lesson_id), None)
    if idx is None:
        raise NotFound("Lesson not found")
    progress = progress_map(db, user_id)
    states = compute_states(lessons, progress)
    lesson = lessons[idx]
    if states[lesson.id] == "locked":
        raise Forbidden("Complete the previous lesson to unlock this one", code="lesson_locked")
    p = progress.get(lesson.id)
    base = _summary(lesson, states[lesson.id])
    return LessonDetail(
        **base.model_dump(),
        unit_title=lesson.unit.title,
        signs=[SignOut.model_validate(s) for s in lesson.signs],
        attempts=p.attempts if p else 0,
        correct_attempts=p.correct_attempts if p else 0,
        best_confidence=p.best_confidence if p else 0.0,
        started_at=p.started_at if p else None,
        completed_at=p.completed_at if p else None,
        next_lesson_id=lessons[idx + 1].id if idx + 1 < len(lessons) else None,
        prev_lesson_id=lessons[idx - 1].id if idx > 0 else None,
    )


def start_lesson(db: Session, user_id: int, lesson_id: int) -> LessonDetail:
    detail = lesson_detail(db, user_id, lesson_id)  # raises if missing / locked
    if detail.state == "available":
        insert_ignore(
            db,
            UserProgress,
            [{"user_id": user_id, "lesson_id": lesson_id, "status": "in_progress", "started_at": utcnow(),
              "attempts": 0, "correct_attempts": 0, "best_confidence": 0.0}],
        )
        db.commit()
        detail = lesson_detail(db, user_id, lesson_id)
    return detail


def is_lesson_unlocked(db: Session, user_id: int, lesson_id: int) -> bool:
    states = compute_states(ordered_lessons(load_units(db)), progress_map(db, user_id))
    return lesson_id in states and states[lesson_id] != "locked"


# ---------------------------------------------------------------- dictionary
def search_signs(db: Session, q: str | None = None, unit_id: int | None = None) -> list[SignListItem]:
    stmt = select(Sign, Lesson, Unit).join(Lesson, Sign.lesson_id == Lesson.id).join(Unit, Lesson.unit_id == Unit.id)
    if q:
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Sign.label).like(like),
                func.lower(Sign.gloss).like(like),
                func.lower(Sign.meaning).like(like),
            )
        )
    if unit_id is not None:
        stmt = stmt.where(Unit.id == unit_id)
    stmt = stmt.order_by(Unit.order, Lesson.order, Sign.id)
    return [
        SignListItem(
            **SignOut.model_validate(sign).model_dump(), unit_id=unit.id, unit_title=unit.title, lesson_title=lesson.title
        )
        for sign, lesson, unit in db.execute(stmt).all()
    ]


def get_sign(db: Session, sign_id: int) -> SignListItem:
    row = db.execute(
        select(Sign, Lesson, Unit)
        .join(Lesson, Sign.lesson_id == Lesson.id)
        .join(Unit, Lesson.unit_id == Unit.id)
        .where(Sign.id == sign_id)
    ).first()
    if row is None:
        raise NotFound("Sign not found")
    sign, lesson, unit = row
    return SignListItem(
        **SignOut.model_validate(sign).model_dump(), unit_id=unit.id, unit_title=unit.title, lesson_title=lesson.title
    )


def all_sign_labels(db: Session) -> list[str]:
    return list(db.scalars(select(Sign.label).order_by(Sign.id)))


# ---------------------------------------------------------------- practice results
@dataclass
class LessonPracticeOutcome:
    attempt_id: int
    correct: bool
    lesson_completed: bool
    rewards: RewardSummary


def record_lesson_attempt(
    db: Session,
    user_id: int,
    sign: Sign,
    *,
    predicted_label: str | None,
    confidence: float,
    votes: int,
    provider: str,
) -> LessonPracticeOutcome:
    """Store a lesson practice check. Correct -> lesson completed (first time) and +10 XP.

    Re-practising an already completed lesson still earns XP, at most once per lesson per day.
    """
    correct = predicted_label is not None and predicted_label == sign.label
    attempt = PracticeAttempt(
        user_id=user_id,
        sign_id=sign.id,
        lesson_id=sign.lesson_id,
        mode="lesson",
        provider=provider,
        predicted_label=predicted_label,
        confidence=round(float(confidence), 4),
        votes=votes,
        is_correct=correct,
    )
    db.add(attempt)
    insert_ignore(
        db,
        UserProgress,
        [{"user_id": user_id, "lesson_id": sign.lesson_id, "status": "in_progress", "started_at": utcnow(),
          "attempts": 0, "correct_attempts": 0, "best_confidence": 0.0}],
    )
    p = db.scalar(select(UserProgress).where(UserProgress.user_id == user_id, UserProgress.lesson_id == sign.lesson_id))
    p.attempts = (p.attempts or 0) + 1
    newly_completed = False
    earned = 0
    if correct:
        p.correct_attempts = (p.correct_attempts or 0) + 1
        p.best_confidence = max(p.best_confidence or 0.0, float(confidence))
        if p.status != "completed":
            p.status = "completed"
            p.completed_at = utcnow()
            newly_completed = True
        today = local_today()
        if p.last_xp_date != today:
            p.last_xp_date = today
            earned = XP_PER_CORRECT_SIGN
    rewards = gamification.record_activity(
        db,
        user_id,
        practiced=1,
        lessons_completed=1 if newly_completed else 0,
        earned_xp=earned,
        xp_reason="lesson_correct",
        successful=correct,
    )
    db.commit()
    return LessonPracticeOutcome(attempt.id, correct, newly_completed, rewards)
