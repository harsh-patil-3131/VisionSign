"""Home summary, profile statistics and the weekly XP leaderboard."""
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.timeutil import week_bounds_utc
from app.models import PracticeAttempt, Sign, TestSession, User, UserStats, XPEvent
from app.schemas.progress import (
    AttemptOut,
    ContinueLearning,
    HomeSummary,
    LeaderboardEntry,
    LeaderboardOut,
    PracticeSummary,
    ProfileStats,
    QuestOut,
    StatsOut,
    TestSummary,
    UnitProgressOut,
)
from app.services import gamification, learning_service
from app.services.gamification import XP_PER_LEVEL


# ---------------------------------------------------------------- leaderboard
def weekly_leaderboard(db: Session, current_user_id: int | None = None, limit: int = 50) -> LeaderboardOut:
    start, end = week_bounds_utc()
    weekly = (
        select(XPEvent.user_id, func.sum(XPEvent.amount).label("xp"))
        .where(XPEvent.created_at >= start, XPEvent.created_at < end)
        .group_by(XPEvent.user_id)
        .subquery()
    )
    rows = db.execute(
        select(User.id, User.username, User.display_name, UserStats.level, weekly.c.xp)
        .join(weekly, weekly.c.user_id == User.id)
        .outerjoin(UserStats, UserStats.user_id == User.id)
        .where(User.is_active.is_(True), weekly.c.xp > 0)
        .order_by(weekly.c.xp.desc(), User.username.asc())
    ).all()

    entries: list[LeaderboardEntry] = []
    me: LeaderboardEntry | None = None
    rank, prev_xp = 0, None
    for position, (uid, username, display, level, xp) in enumerate(rows, start=1):
        if xp != prev_xp:  # standard competition ranking (ties share a rank)
            rank, prev_xp = position, xp
        entry = LeaderboardEntry(
            rank=rank,
            user_id=uid,
            username=username,
            display_name=display,
            level=level or 1,
            weekly_xp=int(xp),
            is_current_user=uid == current_user_id,
        )
        if position <= limit:
            entries.append(entry)
        if uid == current_user_id:
            me = entry
    if me is None and current_user_id is not None:
        user = db.get(User, current_user_id)
        if user is not None:
            stats = gamification.get_stats(db, user.id)
            me = LeaderboardEntry(
                rank=0,
                user_id=user.id,
                username=user.username,
                display_name=user.display_name,
                level=stats.level,
                weekly_xp=0,
                is_current_user=True,
            )
    return LeaderboardOut(week_start=start, week_end=end, entries=entries, me=me)


# ---------------------------------------------------------------- stats
def build_stats(db: Session, user_id: int) -> StatsOut:
    stats = gamification.get_stats(db, user_id)
    board = weekly_leaderboard(db, user_id, limit=0)
    total_lessons = len(learning_service.ordered_lessons(learning_service.load_units(db)))
    return StatsOut(
        total_xp=stats.total_xp,
        level=stats.level,
        xp_into_level=stats.total_xp % XP_PER_LEVEL,
        xp_for_next_level=XP_PER_LEVEL,
        current_streak=gamification.effective_streak(stats),
        longest_streak=stats.longest_streak,
        lessons_completed=stats.lessons_completed,
        total_lessons=total_lessons,
        weekly_xp=board.me.weekly_xp if board.me else 0,
        weekly_rank=board.me.rank if board.me and board.me.rank > 0 else None,
    )


def quests_today(db: Session, user_id: int) -> list[QuestOut]:
    quests = gamification.ensure_daily_quests(db, user_id)
    db.commit()
    return [QuestOut.model_validate(q) for q in quests]


def home_summary(db: Session, user: User) -> HomeSummary:
    units = learning_service.roadmap(db, user.id)
    current = next((u for u in units if u.state != "completed"), units[-1] if units else None)
    if current is None:
        raise RuntimeError("No learning content seeded")
    next_lesson = next((lesson for lesson in current.lessons if lesson.state in ("in_progress", "available")), None)
    cont = ContinueLearning(
        unit_id=current.id,
        unit_title=f"Unit {current.order}: {current.title}",
        unit_description=current.description,
        unit_progress_percent=current.progress_percent,
        next_lesson_id=next_lesson.id if next_lesson else None,
        next_lesson_title=next_lesson.title if next_lesson else None,
        all_completed=all(u.state == "completed" for u in units),
    )
    quests = quests_today(db, user.id)
    return HomeSummary(display_name=user.display_name, stats=build_stats(db, user.id), continue_learning=cont, quests=quests)


def recent_attempts(db: Session, user_id: int, limit: int = 20) -> list[AttemptOut]:
    rows = db.execute(
        select(PracticeAttempt, Sign.label)
        .join(Sign, Sign.id == PracticeAttempt.sign_id)
        .where(PracticeAttempt.user_id == user_id)
        .order_by(PracticeAttempt.created_at.desc(), PracticeAttempt.id.desc())
        .limit(limit)
    ).all()
    return [
        AttemptOut(
            id=a.id,
            sign_id=a.sign_id,
            sign_label=label,
            mode=a.mode,
            predicted_label=a.predicted_label,
            confidence=a.confidence,
            votes=a.votes,
            is_correct=a.is_correct,
            provider=a.provider,
            created_at=a.created_at,
        )
        for a, label in rows
    ]


def profile_stats(db: Session, user: User) -> ProfileStats:
    units = learning_service.roadmap(db, user.id)
    total, correct = db.execute(
        select(func.count(PracticeAttempt.id), func.coalesce(func.sum(case((PracticeAttempt.is_correct.is_(True), 1), else_=0)), 0)).where(
            PracticeAttempt.user_id == user.id
        )
    ).one()
    finished = list(
        db.scalars(
            select(TestSession)
            .where(TestSession.user_id == user.id, TestSession.status == "completed")
            .order_by(TestSession.finished_at.desc())
        )
    )
    return ProfileStats(
        stats=build_stats(db, user.id),
        units=[
            UnitProgressOut(
                unit_id=u.id,
                title=u.title,
                completed_lessons=u.completed_lessons,
                total_lessons=u.total_lessons,
                progress_percent=u.progress_percent,
            )
            for u in units
        ],
        quests=quests_today(db, user.id),
        practice=PracticeSummary(
            total_attempts=int(total),
            correct_attempts=int(correct),
            accuracy_percent=round(100 * int(correct) / int(total)) if total else 0,
        ),
        tests=TestSummary(
            tests_taken=len(finished),
            most_recent_score=finished[0].score if finished else None,
            highest_score=max(t.score for t in finished) if finished else None,
        ),
        recent_attempts=recent_attempts(db, user.id, 10),
    )

