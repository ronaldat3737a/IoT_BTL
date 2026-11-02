from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import AttendanceStatus, Device, ExamRoom, ExamRoomStudent, Student, User
from ..schemas import (
    DeviceOut,
    RoomIn,
    RoomOut,
    RoomStudentOut,
    RoomStudentsAdd,
    RoomStudentsAddResult,
)
from ..security import get_current_user
from ..ws_manager import manager

router = APIRouter(prefix="/api/exam-rooms", tags=["Phòng thi"], dependencies=[Depends(get_current_user)])


def get_room_or_404(db: Session, room_id: int) -> ExamRoom:
    room = db.get(ExamRoom, room_id)
    if room is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Không tìm thấy phòng thi")
    return room


def rooms_with_counts(db: Session, rooms: list[ExamRoom]) -> list[RoomOut]:
    room_ids = [room.id for room in rooms]
    student_counts = {
        room_id: (total, present)
        for room_id, total, present in db.execute(
            select(
                ExamRoomStudent.room_id,
                func.count(),
                func.sum(
                    case((ExamRoomStudent.attendance_status == AttendanceStatus.PRESENT, 1), else_=0)
                ),
            )
            .where(ExamRoomStudent.room_id.in_(room_ids))
            .group_by(ExamRoomStudent.room_id)
        )
    }
    device_counts = dict(
        db.execute(
            select(Device.assigned_room_id, func.count())
            .where(Device.assigned_room_id.in_(room_ids))
            .group_by(Device.assigned_room_id)
        ).all()
    )
    return [
        RoomOut.from_room(
            room,
            total_students=student_counts.get(room.id, (0, 0))[0],
            present_count=student_counts.get(room.id, (0, 0))[1],
            device_count=device_counts.get(room.id, 0),
        )
        for room in rooms
    ]


@router.get("", response_model=list[RoomOut])
def list_rooms(
    exam_date: date | None = None,
    is_open: bool | None = None,
    db: Session = Depends(get_db),
) -> list[RoomOut]:
    query = select(ExamRoom).order_by(ExamRoom.exam_date.desc(), ExamRoom.start_time, ExamRoom.id)
    if exam_date is not None:
        query = query.where(ExamRoom.exam_date == exam_date)
    if is_open is not None:
        query = query.where(ExamRoom.is_open == is_open)
    return rooms_with_counts(db, list(db.scalars(query).all()))


@router.post("", response_model=RoomOut, status_code=status.HTTP_201_CREATED)
def create_room(
    body: RoomIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> RoomOut:
    # Mặc định đóng: giáo viên chủ động mở khi bắt đầu điểm danh
    room = ExamRoom(**body.model_dump(), is_open=False, created_by=user.id)
    db.add(room)
    db.commit()
    return rooms_with_counts(db, [room])[0]


@router.get("/{room_id}", response_model=RoomOut)
def get_room(room_id: int, db: Session = Depends(get_db)) -> RoomOut:
    return rooms_with_counts(db, [get_room_or_404(db, room_id)])[0]


@router.put("/{room_id}", response_model=RoomOut)
def update_room(room_id: int, body: RoomIn, db: Session = Depends(get_db)) -> RoomOut:
    room = get_room_or_404(db, room_id)
    for field, value in body.model_dump().items():
        setattr(room, field, value)
    db.commit()
    return rooms_with_counts(db, [room])[0]


@router.delete("/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_room(room_id: int, db: Session = Depends(get_db)) -> None:
    db.delete(get_room_or_404(db, room_id))
    db.commit()


def set_room_open(db: Session, room_id: int, is_open: bool) -> RoomOut:
    room = get_room_or_404(db, room_id)
    room.is_open = is_open
    db.commit()
    manager.publish({"event": "room_status", "room_id": room.id, "is_open": is_open})
    return rooms_with_counts(db, [room])[0]


@router.post("/{room_id}/open", response_model=RoomOut)
def open_room(room_id: int, db: Session = Depends(get_db)) -> RoomOut:
    return set_room_open(db, room_id, True)


@router.post("/{room_id}/close", response_model=RoomOut)
def close_room(room_id: int, db: Session = Depends(get_db)) -> RoomOut:
    return set_room_open(db, room_id, False)


@router.get("/{room_id}/students", response_model=list[RoomStudentOut])
def list_room_students(room_id: int, db: Session = Depends(get_db)) -> list[RoomStudentOut]:
    get_room_or_404(db, room_id)
    entries = db.scalars(
        select(ExamRoomStudent)
        .where(ExamRoomStudent.room_id == room_id)
        .options(joinedload(ExamRoomStudent.student), joinedload(ExamRoomStudent.check_in_device))
        .join(ExamRoomStudent.student)
        .order_by(Student.mssv)
    ).all()
    return [RoomStudentOut.from_entry(entry) for entry in entries]


@router.post("/{room_id}/students", response_model=RoomStudentsAddResult)
def add_room_students(
    room_id: int, body: RoomStudentsAdd, db: Session = Depends(get_db)
) -> RoomStudentsAddResult:
    get_room_or_404(db, room_id)
    # Giữ thứ tự nhập và bỏ MSSV lặp
    requested = list(dict.fromkeys(body.mssv))
    students = {
        student.mssv: student
        for student in db.scalars(select(Student).where(Student.mssv.in_(requested)))
    }
    existing = set(
        db.scalars(select(ExamRoomStudent.student_id).where(ExamRoomStudent.room_id == room_id))
    )

    result = RoomStudentsAddResult()
    for mssv in requested:
        student = students.get(mssv)
        if student is None:
            result.not_found.append(mssv)
        elif student.id in existing:
            result.already_in_room.append(mssv)
        else:
            db.add(ExamRoomStudent(room_id=room_id, student_id=student.id))
            result.added.append(mssv)
    db.commit()
    if result.added:
        manager.publish({"event": "room_students_changed", "room_id": room_id})
    return result


@router.delete("/{room_id}/students/{mssv}", status_code=status.HTTP_204_NO_CONTENT)
def remove_room_student(room_id: int, mssv: str, db: Session = Depends(get_db)) -> None:
    entry = db.scalar(
        select(ExamRoomStudent)
        .join(ExamRoomStudent.student)
        .where(ExamRoomStudent.room_id == room_id, Student.mssv == mssv)
    )
    if entry is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Sinh viên không thuộc phòng này")
    db.delete(entry)
    db.commit()
    manager.publish({"event": "room_students_changed", "room_id": room_id})


@router.get("/{room_id}/devices", response_model=list[DeviceOut])
def list_room_devices(room_id: int, db: Session = Depends(get_db)) -> list[DeviceOut]:
    get_room_or_404(db, room_id)
    devices = db.scalars(
        select(Device)
        .where(Device.assigned_room_id == room_id)
        .options(joinedload(Device.assigned_room))
        .order_by(Device.device_id)
    ).all()
    return [DeviceOut.from_device(device) for device in devices]
