"""XP, levels, streaks, streak rewards and daily quests (FR5)."""
from dataclasses import dataclass, field
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timeutil import local_today, utcnow
from app.db.upsert import insert_ignore
from app.models import DailyQuest, UserStats, XPEvent

XP_PER_CORRECT_SIGN = 10  # report §4.6
XP_PER_LEVEL = 100
STREAK_REWARDS = {3: 20, 7: 50, 30: 200}

# quest_type -> (title, target, xp_reward)
QUEST_DEFINITIONS: dict[str, tuple[str, int, int]] = {
    "practice_signs": ("Practice 5 signs", 5, 15),
    "complete_lesson": ("Complete 1 lesson", 1, 20),
    "earn_xp": ("Earn 30 XP", 30, 10),
}


@dataclass
class RewardSummary:
    xp_awarded: int = 0
    streak: int = 0
    streak_increased: bool = False
    streak_bonus: int = 0
    level_up: bool = False
    level: int = 1
    quests_completed: list[str] = field(default_factory=list)


def level_for_xp(total_xp: int) -> int:
    return total_xp // XP_PER_LEVEL + 1


def effective_streak(stats: UserStats, today: date | None = None) -> int:
    """Streak shown to the user: broken if the last active day is before yesterday."""
    today = today or local_today()
    if stats.last_active_date is None:
        return 0
    if stats.last_active_date >= today - timedelta(days=1):
        return stats.current_streak
    return 0


def get_stats(db: Session, user_id: int) -> UserStats:
    stats = db.get(UserStats, user_id)
    if stats is None:
        stats = UserStats(user_id=user_id, total_xp=0, level=1, current_streak=0, longest_streak=0, lessons_completed=0)
        db.add(stats)
        db.flush()
    return stats


def ensure_daily_quests(db: Session, user_id: int, today: date | None = None) -> list[DailyQuest]:
    today = today or local_today()

    def load() -> dict[str, DailyQuest]:
        stmt = select(DailyQuest).where(DailyQuest.user_id == user_id, DailyQuest.quest_date == today)
        return {q.quest_type: q for q in db.scalars(stmt)}

    existing = load()
    missing = [t for t in QUEST_DEFINITIONS if t not in existing]
    if missing:
        rows = [
            {
                "user_id": user_id,
                "quest_date": today,
                "quest_type": t,
                "title": QUEST_DEFINITIONS[t][0],
                "target": QUEST_DEFINITIONS[t][1],
                "xp_reward": QUEST_DEFINITIONS[t][2],
                "progress": 0,
                "completed": False,
            }
            for t in missing
        ]
        insert_ignore(db, DailyQuest, rows)  # safe if a concurrent request created them first
        existing = load()
    return [existing[t] for t in QUEST_DEFINITIONS]


def _award_xp(db: Session, stats: UserStats, amount: int, reason: str, summary: RewardSummary) -> None:
    if amount <= 0:
        return
    before = stats.level
    stats.total_xp += amount
    stats.level = level_for_xp(stats.total_xp)
    db.add(XPEvent(user_id=stats.user_id, amount=amount, reason=reason, created_at=utcnow()))
    summary.xp_awarded += amount
    summary.level = stats.level
    if stats.level > before:
        summary.level_up = True


def _advance_quest(db: Session, user_id: int, qtype: str, amount: int, stats: UserStats, summary: RewardSummary):
    if amount <= 0:
        return
    for q in ensure_daily_quests(db, user_id):
        if q.quest_type != qtype or q.completed:
            continue
        q.progress = min(q.target, q.progress + amount)
        if q.progress >= q.target:
            q.completed = True
            q.completed_at = utcnow()
            summary.quests_completed.append(q.title)
            # quest bonus XP does not itself count towards the "earn XP" quest (avoids feedback loops)
            _award_xp(db, stats, q.xp_reward, f"quest:{qtype}", summary)


def touch_streak(stats: UserStats, summary: RewardSummary, db: Session, today: date | None = None) -> None:
    """Called on any successful learning activity. Increases the streak at most once per day."""
    today = today or local_today()
    last = stats.last_active_date
    if last == today:
        summary.streak = stats.current_streak
        return
    if last == today - timedelta(days=1):
        stats.current_streak += 1
    else:
        stats.current_streak = 1
    stats.last_active_date = today
    stats.longest_streak = max(stats.longest_streak, stats.current_streak)
    summary.streak = stats.current_streak
    summary.streak_increased = True
    bonus = STREAK_REWARDS.get(stats.current_streak, 0)
    if bonus:
        summary.streak_bonus = bonus
        _award_xp(db, stats, bonus, f"streak:{stats.current_streak}", summary)


def record_activity(
    db: Session,
    user_id: int,
    *,
    practiced: int = 0,
    lessons_completed: int = 0,
    earned_xp: int = 0,
    xp_reason: str = "practice",
    successful: bool = False,
) -> RewardSummary:
    """Apply XP, streak and quest effects of one learning activity. Caller commits."""
    stats = get_stats(db, user_id)
    summary = RewardSummary(level=stats.level, streak=effective_streak(stats))
    ensure_daily_quests(db, user_id)
    if successful:
        touch_streak(stats, summary, db)
    if earned_xp:
        _award_xp(db, stats, earned_xp, xp_reason, summary)
        _advance_quest(db, user_id, "earn_xp", earned_xp + summary.streak_bonus, stats, summary)
    if lessons_completed:
        stats.lessons_completed += lessons_completed
    _advance_quest(db, user_id, "practice_signs", practiced, stats, summary)
    _advance_quest(db, user_id, "complete_lesson", lessons_completed, stats, summary)
    summary.level = stats.level
    return summary
