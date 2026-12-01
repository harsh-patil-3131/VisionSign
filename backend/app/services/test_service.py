"""Sign tests (quizzes): signs from completed lessons, scored by webcam attempts (report §3.1, §3.4)."""
import random

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BadRequest, NotFound
from app.core.timeutil import utcnow
from app.models import PracticeAttempt, Sign, TestSession, UserProgress
from app.schemas.learning import SignOut
from app.schemas.tests import TestItemResult, TestListItem, TestReport, TestSessionOut
from app.services import gamification
from app.services.gamification import XP_PER_CORRECT_SIGN, RewardSummary


def eligible_signs(db: Session, user_id: int) -> list[Sign]:
    completed = select(UserProgress.lesson_id).where(
        UserProgress.user_id == user_id, UserProgress.status == "completed"
    )
    return list(db.scalars(select(Sign).where(Sign.lesson_id.in_(completed)).order_by(Sign.id)))


def _signs_for(db: Session, session: TestSession) -> list[Sign]:
    by_id = {s.id: s for s in db.scalars(select(Sign).where(Sign.id.in_(session.sign_ids)))}
    return [by_id[i] for i in session.sign_ids if i in by_id]


def _out(db: Session, session: TestSession) -> TestSessionOut:
    return TestSessionOut(
        id=session.id,
        status=session.status,
        total=session.total,
        correct=session.correct,
        score=session.score,
        xp_awarded=session.xp_awarded,
        started_at=session.started_at,
        finished_at=session.finished_at,
        signs=[SignOut.model_validate(s) for s in _signs_for(db, session)],
    )


def create_test(db: Session, user_id: int, count: int, sign_ids: list[int] | None) -> TestSessionOut:
    pool = eligible_signs(db, user_id)
    if not pool:
        raise BadRequest("Complete at least one lesson before taking a test", code="no_completed_lessons")
    if sign_ids:
        allowed = {s.id for s in pool}
        chosen_ids = list(dict.fromkeys(sign_ids))
        if not set(chosen_ids) <= allowed:
            raise BadRequest("Tests may only include signs from lessons you have completed", code="sign_not_allowed")
    else:
        chosen_ids = [s.id for s in random.sample(pool, k=min(count, len(pool)))]
    session = TestSession(user_id=user_id, sign_ids=chosen_ids, total=len(chosen_ids))
    db.add(session)
    db.commit()
    return _out(db, session)


def get_owned(db: Session, user_id: int, test_id: int) -> TestSession:
    session = db.get(TestSession, test_id)
    if session is None or session.user_id != user_id:
        raise NotFound("Test not found")
    return session


def record_test_attempt(
    db: Session,
    user_id: int,
    test_id: int,
    sign: Sign,
    *,
    predicted_label: str | None,
    confidence: float,
    votes: int,
    provider: str,
) -> tuple[bool, RewardSummary]:
    session = get_owned(db, user_id, test_id)
    if session.status != "in_progress":
        raise BadRequest("This test is already finished", code="test_finished")
    if sign.id not in session.sign_ids:
        raise BadRequest("This sign is not part of the test", code="sign_not_in_test")
    correct = predicted_label is not None and predicted_label == sign.label
    db.add(
        PracticeAttempt(
            user_id=user_id,
            sign_id=sign.id,
            test_session_id=session.id,
            mode="test",
            provider=provider,
            predicted_label=predicted_label,
            confidence=round(float(confidence), 4),
            votes=votes,
            is_correct=correct,
        )
    )
    rewards = gamification.record_activity(db, user_id, practiced=1)
    db.commit()
    return correct, rewards


def _items(db: Session, session: TestSession) -> list[TestItemResult]:
    attempts = list(db.scalars(select(PracticeAttempt).where(PracticeAttempt.test_session_id == session.id)))
    items = []
    for sign in _signs_for(db, session):
        mine = [a for a in attempts if a.sign_id == sign.id]
        # best attempt: correct first, then most votes, then highest confidence
        best = max(mine, key=lambda a: (a.is_correct, a.votes, a.confidence), default=None)
        items.append(
            TestItemResult(
                sign=SignOut.model_validate(sign),
                evaluated=bool(mine),
                correct=bool(best and best.is_correct),
                best_predicted_label=best.predicted_label if best else None,
                best_confidence=best.confidence if best else 0.0,
                votes=best.votes if best else 0,
                attempts=len(mine),
            )
        )
    return items


def finish_test(db: Session, user_id: int, test_id: int) -> TestReport:
    session = get_owned(db, user_id, test_id)
    if session.status == "in_progress":
        items = _items(db, session)
        session.correct = sum(1 for i in items if i.correct)
        session.score = round(100 * session.correct / session.total, 1) if session.total else 0.0
        session.status = "completed"
        session.finished_at = utcnow()
        xp = XP_PER_CORRECT_SIGN * session.correct
        rewards = gamification.record_activity(
            db, user_id, earned_xp=xp, xp_reason="test", successful=session.correct > 0
        )
        session.xp_awarded = rewards.xp_awarded
        db.commit()
    return report(db, user_id, test_id)


def report(db: Session, user_id: int, test_id: int) -> TestReport:
    session = get_owned(db, user_id, test_id)
    items = _items(db, session)
    evaluated = sorted((i for i in items if i.evaluated), key=lambda i: (-i.votes, -i.best_confidence))
    not_evaluated = [i for i in items if not i.evaluated]
    return TestReport(**_out(db, session).model_dump(), evaluated=evaluated, not_evaluated=not_evaluated)


def list_tests(db: Session, user_id: int) -> list[TestListItem]:
    rows = db.scalars(
        select(TestSession).where(TestSession.user_id == user_id).order_by(TestSession.started_at.desc()).limit(50)
    )
    return [
        TestListItem(
            id=t.id,
            status=t.status,
            total=t.total,
            correct=t.correct,
            score=t.score,
            started_at=t.started_at,
            finished_at=t.finished_at,
        )
        for t in rows
    ]
