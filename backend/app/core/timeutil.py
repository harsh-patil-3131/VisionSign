"""Time helpers. All timestamps are stored as naive UTC; 'days' and 'weeks' use the app timezone."""
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.core.config import get_settings


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def app_tz() -> ZoneInfo:
    return ZoneInfo(get_settings().app_timezone)


def local_today(now_utc: datetime | None = None) -> date:
    now = (now_utc or utcnow()).replace(tzinfo=timezone.utc)
    return now.astimezone(app_tz()).date()


def week_bounds_utc(now_utc: datetime | None = None) -> tuple[datetime, datetime]:
    """Monday 00:00 -> next Monday 00:00 in the app timezone, returned as naive UTC datetimes."""
    today = local_today(now_utc)
    monday = today - timedelta(days=today.weekday())
    start_local = datetime(monday.year, monday.month, monday.day, tzinfo=app_tz())
    end_local = start_local + timedelta(days=7)
    to_utc = lambda d: d.astimezone(timezone.utc).replace(tzinfo=None)  # noqa: E731
    return to_utc(start_local), to_utc(end_local)
