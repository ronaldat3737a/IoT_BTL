"""Thời gian: lưu theo UTC, tính "hôm nay" theo giờ Việt Nam (không có giờ mùa hè)."""
from datetime import date, datetime, timedelta, timezone

LOCAL_TZ = timezone(timedelta(hours=7))
LOCAL_TZ_NAME = "Asia/Ho_Chi_Minh"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def local_today() -> date:
    return datetime.now(LOCAL_TZ).date()


def local_day_bounds(day: date) -> tuple[datetime, datetime]:
    """Khoảng [đầu ngày, đầu ngày hôm sau) của một ngày theo giờ Việt Nam."""
    start = datetime(day.year, day.month, day.day, tzinfo=LOCAL_TZ)
    return start, start + timedelta(days=1)
