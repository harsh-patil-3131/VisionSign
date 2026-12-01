from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class QuestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    quest_type: str
    title: str
    target: int
    progress: int
    xp_reward: int
    completed: bool
    quest_date: date


class StatsOut(BaseModel):
    total_xp: int
    level: int
    xp_into_level: int
    xp_for_next_level: int
    current_streak: int
    longest_streak: int
    lessons_completed: int
    total_lessons: int
    weekly_xp: int
    weekly_rank: int | None


class ContinueLearning(BaseModel):
    unit_id: int
    unit_title: str
    unit_description: str
    unit_progress_percent: int
    next_lesson_id: int | None
    next_lesson_title: str | None
    all_completed: bool


class HomeSummary(BaseModel):
    display_name: str
    stats: StatsOut
    continue_learning: ContinueLearning
    quests: list[QuestOut]


class UnitProgressOut(BaseModel):
    unit_id: int
    title: str
    completed_lessons: int
    total_lessons: int
    progress_percent: int


class AttemptOut(BaseModel):
    id: int
    sign_id: int
    sign_label: str
    mode: str
    predicted_label: str | None
    confidence: float
    votes: int
    is_correct: bool
    provider: str
    created_at: datetime


class PracticeSummary(BaseModel):
    total_attempts: int
    correct_attempts: int
    accuracy_percent: int


class TestSummary(BaseModel):
    tests_taken: int
    most_recent_score: float | None
    highest_score: float | None


class ProfileStats(BaseModel):
    stats: StatsOut
    units: list[UnitProgressOut]
    quests: list[QuestOut]
    practice: PracticeSummary
    tests: TestSummary
    recent_attempts: list[AttemptOut]


class LeaderboardEntry(BaseModel):
    rank: int
    user_id: int
    username: str
    display_name: str
    level: int
    weekly_xp: int
    is_current_user: bool


class LeaderboardOut(BaseModel):
    week_start: datetime
    week_end: datetime
    entries: list[LeaderboardEntry]
    me: LeaderboardEntry | None = Field(description="Current user's own row (also when outside the top list)")
