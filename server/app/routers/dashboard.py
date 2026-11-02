from fastapi import APIRouter, Depends
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, joinedload

from ..clock import LOCAL_TZ_NAME, local_day_bounds, local_today
from ..database import get_db
from ..models import (
    AttendanceStatus,
    Device,
    ExamRoom,
    ExamRoomStudent,
    ScanLog,
    Student,
)
from ..scan_service import RESULT_ACCEPTED, RESULT_DENIED, is_online
from ..schemas import DashboardStats, ScanLogOut
from ..security import get_current_user

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"], dependencies=[Depends(get_current_user)])

RECENT_SCAN_LIMIT = 10


@router.get("/stats", response_model=DashboardStats)
def get_stats(db: Session = Depends(get_db)) -> DashboardStats:
    today = local_today()
    day_start, day_end = local_day_bounds(today)
    in_today = (ScanLog.scanned_at >= day_start, ScanLog.scanned_at < day_end)

    last_seen_values = db.scalars(select(Device.last_seen)).all()

    is_accepted = ScanLog.result == RESULT_ACCEPTED
    is_denied = ScanLog.result == RESULT_DENIED
    accepted_today, denied_today = db.execute(
        select(
            func.coalesce(func.sum(case((is_accepted, 1), else_=0)), 0),
            func.coalesce(func.sum(case((is_denied, 1), else_=0)), 0),
        ).where(*in_today)
    ).one()

    hour = func.date_trunc("hour", func.timezone(LOCAL_TZ_NAME, ScanLog.scanned_at))
    scans_by_hour = [
        {"hour": row.hour.strftime("%H:00"), "accepted": row.accepted, "denied": row.denied}
        for row in db.execute(
            select(
                hour.label("hour"),
                func.sum(case((is_accepted, 1), else_=0)).label("accepted"),
                func.sum(case((is_denied, 1), else_=0)).label("denied"),
            )
            .where(*in_today)
            .group_by(hour)
            .order_by(hour)
        )
    ]
    scans_by_type = [
        {"scan_type": scan_type, "count": count}
        for scan_type, count in db.execute(
            select(ScanLog.scan_type, func.count())
            .where(*in_today)
            .group_by(ScanLog.scan_type)
            .order_by(func.count().desc())
        )
    ]
    denied_by_reason = [
        {"reason": reason, "count": count}
        for reason, count in db.execute(
            select(ScanLog.reason, func.count())
            .where(*in_today, is_denied)
            .group_by(ScanLog.reason)
            .order_by(func.count().desc())
        )
    ]

    present_today, enrolled_today = db.execute(
        select(
            func.coalesce(
                func.sum(
                    case((ExamRoomStudent.attendance_status == AttendanceStatus.PRESENT, 1), else_=0)
                ),
                0,
            ),
            func.count(),
        )
        .select_from(ExamRoomStudent)
        .join(ExamRoomStudent.room)
        .where(ExamRoom.exam_date == today)
    ).one()

    open_rooms = [
        {
            "id": row.id,
            "room_name": row.room_name,
            "subject": row.subject,
            "present_count": row.present_count,
            "total_students": row.total_students,
        }
        for row in db.execute(
            select(
                ExamRoom.id,
                ExamRoom.room_name,
                ExamRoom.subject,
                func.coalesce(
                    func.sum(
                        case((ExamRoomStudent.attendance_status == AttendanceStatus.PRESENT, 1), else_=0)
                    ),
                    0,
                ).label("present_count"),
                func.count(ExamRoomStudent.id).label("total_students"),
            )
            .outerjoin(ExamRoomStudent, ExamRoomStudent.room_id == ExamRoom.id)
            .where(ExamRoom.is_open.is_(True))
            .group_by(ExamRoom.id)
            .order_by(ExamRoom.exam_date.desc(), ExamRoom.start_time)
        )
    ]

    recent_scans = db.scalars(
        select(ScanLog)
        .options(joinedload(ScanLog.student), joinedload(ScanLog.room))
        .order_by(ScanLog.scanned_at.desc(), ScanLog.id.desc())
        .limit(RECENT_SCAN_LIMIT)
    ).all()

    return DashboardStats(
        students_total=db.scalar(select(func.count()).select_from(Student)),
        rooms_today=db.scalar(
            select(func.count()).select_from(ExamRoom).where(ExamRoom.exam_date == today)
        ),
        rooms_open=len(open_rooms),
        devices_total=len(last_seen_values),
        devices_online=sum(is_online(last_seen) for last_seen in last_seen_values),
        scans_today=accepted_today + denied_today,
        accepted_today=accepted_today,
        denied_today=denied_today,
        present_today=present_today,
        enrolled_today=enrolled_today,
        scans_by_hour=scans_by_hour,
        scans_by_type=scans_by_type,
        denied_by_reason=denied_by_reason,
        open_rooms=open_rooms,
        recent_scans=[ScanLogOut.from_log(log) for log in recent_scans],
    )
