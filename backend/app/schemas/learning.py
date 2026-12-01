from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

LessonState = Literal["locked", "available", "in_progress", "completed"]


class SignOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    label: str
    gloss: str
    meaning: str
    how_to: str
    handshape: str
    movement: str
    tips: str
    lesson_id: int


class SignListItem(SignOut):
    unit_id: int
    unit_title: str
    lesson_title: str


class LessonSummary(BaseModel):
    id: int
    unit_id: int
    order: int
    title: str
    description: str
    xp_reward: int
    state: LessonState
    sign_labels: list[str]


class UnitOut(BaseModel):
    id: int
    order: int
    title: str
    description: str
    lessons: list[LessonSummary]
    completed_lessons: int
    total_lessons: int
    progress_percent: int
    state: LessonState  # locked if its first lesson is locked; completed if all lessons done


class LessonDetail(LessonSummary):
    unit_title: str
    signs: list[SignOut]
    attempts: int
    correct_attempts: int
    best_confidence: float
    started_at: datetime | None
    completed_at: datetime | None
    next_lesson_id: int | None
    prev_lesson_id: int | None
