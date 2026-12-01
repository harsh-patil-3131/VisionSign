from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.learning import SignOut


class CreateTestRequest(BaseModel):
    count: int = Field(default=5, ge=1, le=15)
    sign_ids: list[int] | None = Field(default=None, max_length=15)


class TestItemResult(BaseModel):
    sign: SignOut
    evaluated: bool
    correct: bool
    best_predicted_label: str | None
    best_confidence: float
    votes: int
    attempts: int


class TestSessionOut(BaseModel):
    id: int
    status: str
    total: int
    correct: int
    score: float
    xp_awarded: int
    started_at: datetime
    finished_at: datetime | None
    signs: list[SignOut]


class TestReport(TestSessionOut):
    evaluated: list[TestItemResult]  # sorted by votes, then confidence (report §3.1)
    not_evaluated: list[TestItemResult]


class TestListItem(BaseModel):
    id: int
    status: str
    total: int
    correct: int
    score: float
    started_at: datetime
    finished_at: datetime | None
