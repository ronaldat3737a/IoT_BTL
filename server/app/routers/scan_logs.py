from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from ..clock import local_day_bounds
from ..database import get_db
from ..models import ScanLog
from ..schemas import ScanLogOut, ScanLogPage
from ..security import get_current_user

router = APIRouter(prefix="/api/scan-logs", tags=["Nhật ký quét"], dependencies=[Depends(get_current_user)])


@router.get("", response_model=ScanLogPage)
def list_scan_logs(
    room_id: int | None = None,
    device_id: str | None = Query(default=None, max_length=37),
    scan_type: str | None = Query(default=None, pattern="^(rfid|qr|cccd)$"),
    result: str | None = Query(default=None, pattern="^(accepted|denied)$"),
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> ScanLogPage:
    conditions = []
    if room_id is not None:
        conditions.append(ScanLog.room_id == room_id)
    if device_id:
        conditions.append(ScanLog.device_id == device_id)
    if scan_type:
        conditions.append(ScanLog.scan_type == scan_type)
    if result:
        conditions.append(ScanLog.result == result)
    if date_from:
        conditions.append(ScanLog.scanned_at >= local_day_bounds(date_from)[0])
    if date_to:
        conditions.append(ScanLog.scanned_at < local_day_bounds(date_to)[1])

    total = db.scalar(select(func.count()).select_from(ScanLog).where(*conditions))
    logs = db.scalars(
        select(ScanLog)
        .where(*conditions)
        .options(joinedload(ScanLog.student), joinedload(ScanLog.room))
        .order_by(ScanLog.scanned_at.desc(), ScanLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return ScanLogPage(
        items=[ScanLogOut.from_log(log) for log in logs], total=total, page=page, page_size=page_size
    )
