from fastapi import APIRouter, status

from app.core.deps import DB, CurrentUser
from app.schemas.tests import CreateTestRequest, TestListItem, TestReport, TestSessionOut
from app.services import test_service

router = APIRouter(prefix="/api/tests", tags=["Sign Tests"])


@router.post("", response_model=TestSessionOut, status_code=status.HTTP_201_CREATED)
def create(body: CreateTestRequest, user: CurrentUser, db: DB):
    """Start a test with signs from completed lessons. Signs are performed over /ws/practice (mode=test)."""
    return test_service.create_test(db, user.id, body.count, body.sign_ids)


@router.get("", response_model=list[TestListItem])
def list_tests(user: CurrentUser, db: DB):
    return test_service.list_tests(db, user.id)


@router.get("/{test_id}", response_model=TestReport)
def get_test(test_id: int, user: CurrentUser, db: DB):
    return test_service.report(db, user.id, test_id)


@router.post("/{test_id}/finish", response_model=TestReport)
def finish(test_id: int, user: CurrentUser, db: DB):
    """Score the test, award XP and return the report (evaluated signs sorted by votes, then confidence)."""
    return test_service.finish_test(db, user.id, test_id)
