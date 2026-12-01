from fastapi import APIRouter, Query

from app.core.deps import DB, CurrentUser
from app.schemas.progress import AttemptOut, HomeSummary, LeaderboardOut, ProfileStats, QuestOut
from app.services import progress_service

router = APIRouter(prefix="/api", tags=["Progress & Leaderboard"])


@router.get("/progress/summary", response_model=HomeSummary)
def summary(user: CurrentUser, db: DB):
    """Home dashboard: continue-learning card, streak, XP, league position and today's quests."""
    return progress_service.home_summary(db, user)


@router.get("/progress/stats", response_model=ProfileStats)
def stats(user: CurrentUser, db: DB):
    """Profile: XP, level, streaks, unit progress, daily tasks, practice accuracy and test scores."""
    return progress_service.profile_stats(db, user)


@router.get("/practice/attempts", response_model=list[AttemptOut])
def attempts(user: CurrentUser, db: DB, limit: int = Query(default=20, ge=1, le=100)):
    return progress_service.recent_attempts(db, user.id, limit)


@router.get("/quests/today", response_model=list[QuestOut])
def quests(user: CurrentUser, db: DB):
    return progress_service.quests_today(db, user.id)


@router.get("/leaderboard/weekly", response_model=LeaderboardOut)
def leaderboard(user: CurrentUser, db: DB, limit: int = Query(default=50, ge=1, le=100)):
    """Weekly ranking by XP earned since Monday 00:00 (app timezone)."""
    return progress_service.weekly_leaderboard(db, user.id, limit)
