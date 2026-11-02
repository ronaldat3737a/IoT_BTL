"""Các bảng dữ liệu. Thay đổi ở đây cần có migration tương ứng trong migrations/."""
import enum
from datetime import date, datetime, time

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    MetaData,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class StudentStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    BLOCKED = "BLOCKED"


class AttendanceStatus(str, enum.Enum):
    PENDING = "PENDING"
    PRESENT = "PRESENT"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Student(Base):
    __tablename__ = "students"

    id: Mapped[int] = mapped_column(primary_key=True)
    mssv: Mapped[str] = mapped_column(String(10), unique=True)
    full_name: Mapped[str] = mapped_column(String(255))
    card_uid: Mapped[str | None] = mapped_column(String(32), unique=True)
    # CCCD không lưu dạng rõ: bản mã để xem lại, HMAC để tra cứu và kiểm tra trùng,
    # 4 số cuối để hiển thị dạng che mà không cần giải mã.
    cccd_encrypted: Mapped[str | None] = mapped_column(Text)
    cccd_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    cccd_last4: Mapped[str | None] = mapped_column(String(4))
    email: Mapped[str | None] = mapped_column(String(255))
    faculty: Mapped[str | None] = mapped_column(String(255))
    class_name: Mapped[str | None] = mapped_column(String(100))
    course_year: Mapped[str | None] = mapped_column(String(20))
    status: Mapped[StudentStatus] = mapped_column(
        Enum(StudentStatus, native_enum=False, length=16, create_constraint=True, name="status"),
        default=StudentStatus.ACTIVE,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    room_entries: Mapped[list["ExamRoomStudent"]] = relationship(
        back_populates="student", cascade="all, delete-orphan", passive_deletes=True
    )


class ExamRoom(Base):
    __tablename__ = "exam_rooms"

    id: Mapped[int] = mapped_column(primary_key=True)
    room_name: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(255))
    exam_date: Mapped[date] = mapped_column(Date, index=True)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    is_open: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    student_entries: Mapped[list["ExamRoomStudent"]] = relationship(
        back_populates="room", cascade="all, delete-orphan", passive_deletes=True
    )
    devices: Mapped[list["Device"]] = relationship(back_populates="assigned_room")


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[str] = mapped_column(String(37), unique=True)
    name: Mapped[str] = mapped_column(String(255))
    assigned_room_id: Mapped[int | None] = mapped_column(
        ForeignKey("exam_rooms.id", ondelete="SET NULL"), index=True
    )
    last_seen: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fw_version: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    assigned_room: Mapped[ExamRoom | None] = relationship(back_populates="devices")


class ExamRoomStudent(Base):
    __tablename__ = "exam_room_students"
    __table_args__ = (UniqueConstraint("room_id", "student_id", name="uq_exam_room_students_room_student"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("exam_rooms.id", ondelete="CASCADE"))
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    attendance_status: Mapped[AttendanceStatus] = mapped_column(
        Enum(AttendanceStatus, native_enum=False, length=16, create_constraint=True, name="attendance_status"),
        default=AttendanceStatus.PENDING,
    )
    checked_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    check_in_device_id: Mapped[int | None] = mapped_column(ForeignKey("devices.id", ondelete="SET NULL"))
    check_in_method: Mapped[str | None] = mapped_column(String(8))

    room: Mapped[ExamRoom] = relationship(back_populates="student_entries")
    student: Mapped[Student] = relationship(back_populates="room_entries")
    check_in_device: Mapped[Device | None] = relationship()


class ScanLog(Base):
    """Nhật ký mọi lượt quét.

    `identifier_masked` giữ nguyên UID và MSSV (giáo viên cần UID để đăng ký thẻ mới),
    còn CCCD luôn ở dạng che. Không bao giờ lưu chuỗi QR thô.
    """

    __tablename__ = "scan_logs"
    __table_args__ = (Index("ix_scan_logs_room_scanned", "room_id", "scanned_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[str] = mapped_column(String(37), index=True)
    room_id: Mapped[int | None] = mapped_column(ForeignKey("exam_rooms.id", ondelete="SET NULL"))
    scan_type: Mapped[str] = mapped_column(String(8))
    identifier_masked: Mapped[str | None] = mapped_column(String(64))
    student_id: Mapped[int | None] = mapped_column(ForeignKey("students.id", ondelete="SET NULL"))
    result: Mapped[str] = mapped_column(String(16))
    reason: Mapped[str | None] = mapped_column(String(32))
    scanned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

    student: Mapped[Student | None] = relationship()
    room: Mapped[ExamRoom | None] = relationship()
