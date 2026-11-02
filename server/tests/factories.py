"""Tạo dữ liệu giả cho test. Mọi số CCCD và họ tên đều là giả."""
from datetime import date, time

from app.models import Device, ExamRoom, ExamRoomStudent, Student, StudentStatus
from app.pii import set_student_cccd

FAKE_CCCD = "001200000123"
FAKE_UID = "0A1B2C3D4E5F"
FAKE_MSSV = "20210001"
FAKE_NAME = "Nguyễn Văn An"
DEVICE_ID = "toolhub_kiosk_test"


def make_room(db, *, is_open=True, room_name="Phòng D3-101", exam_date=date(2026, 11, 3)) -> ExamRoom:
    room = ExamRoom(
        room_name=room_name,
        subject="IoT",
        exam_date=exam_date,
        start_time=time(8, 0),
        end_time=time(10, 0),
        is_open=is_open,
    )
    db.add(room)
    db.commit()
    return room


def make_device(db, room=None, device_id=DEVICE_ID, name="Kiosk thử") -> Device:
    device = Device(device_id=device_id, name=name, assigned_room_id=room.id if room else None)
    db.add(device)
    db.commit()
    db.refresh(device)
    return device


def make_student(
    db,
    *,
    mssv=FAKE_MSSV,
    full_name=FAKE_NAME,
    card_uid=FAKE_UID,
    cccd=FAKE_CCCD,
    status=StudentStatus.ACTIVE,
) -> Student:
    student = Student(mssv=mssv, full_name=full_name, card_uid=card_uid, status=status)
    set_student_cccd(student, cccd)
    db.add(student)
    db.commit()
    return student


def add_to_room(db, room, student) -> ExamRoomStudent:
    entry = ExamRoomStudent(room_id=room.id, student_id=student.id)
    db.add(entry)
    db.commit()
    return entry
