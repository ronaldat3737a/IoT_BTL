"""Dữ liệu vào và ra của API."""
import re
from datetime import date, datetime, time
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from .identifiers import (
    is_valid_card_uid,
    is_valid_cccd,
    is_valid_mssv,
    normalize_card_uid,
    normalize_name,
)
from .models import AttendanceStatus, StudentStatus
from .pii import mask_last4
from .scan_service import is_online


def _blank_to_none(value):
    if isinstance(value, str) and not value.strip():
        return None
    return value.strip() if isinstance(value, str) else value


def validate_mssv(value: str) -> str:
    if not is_valid_mssv(value):
        raise ValueError("MSSV phải gồm 6 đến 10 chữ số")
    return value


def validate_cccd(value: str | None) -> str | None:
    if value is not None and not is_valid_cccd(value):
        raise ValueError("CCCD phải gồm đúng 12 chữ số")
    return value


def validate_card_uid(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = normalize_card_uid(value)
    if not is_valid_card_uid(normalized):
        raise ValueError("Card UID phải gồm 4 đến 32 ký tự hex (0-9, A-F)")
    return normalized


def validate_full_name(value: str) -> str:
    normalized = normalize_name(value)
    if not normalized:
        raise ValueError("Họ tên không được để trống")
    return normalized


def validate_email(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = value.lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
        raise ValueError("Email không hợp lệ")
    return normalized


Mssv = Annotated[str, BeforeValidator(_blank_to_none), AfterValidator(validate_mssv)]
FullName = Annotated[str, Field(max_length=255), AfterValidator(validate_full_name)]
OptionalCccd = Annotated[str | None, BeforeValidator(_blank_to_none), AfterValidator(validate_cccd)]
OptionalCardUid = Annotated[str | None, BeforeValidator(_blank_to_none), AfterValidator(validate_card_uid)]
OptionalEmail = Annotated[str | None, BeforeValidator(_blank_to_none), AfterValidator(validate_email)]
# max_length đặt trên riêng phần str: ô trống đã được đổi thành None trước khi kiểm tra độ dài
OptionalText255 = Annotated[Annotated[str, Field(max_length=255)] | None, BeforeValidator(_blank_to_none)]
OptionalText100 = Annotated[Annotated[str, Field(max_length=100)] | None, BeforeValidator(_blank_to_none)]
OptionalText20 = Annotated[Annotated[str, Field(max_length=20)] | None, BeforeValidator(_blank_to_none)]
RequiredText255 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class LoginRequest(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class StudentCreate(BaseModel):
    mssv: Mssv
    full_name: FullName
    card_uid: OptionalCardUid = None
    cccd: OptionalCccd = None
    email: OptionalEmail = None
    faculty: OptionalText255 = None
    class_name: OptionalText100 = None
    course_year: OptionalText20 = None
    status: StudentStatus = StudentStatus.ACTIVE


class StudentUpdate(BaseModel):
    """Chỉ cập nhật các trường được gửi lên. Gửi chuỗi rỗng để xóa trường đó."""

    full_name: FullName | None = None
    card_uid: OptionalCardUid = None
    cccd: OptionalCccd = None
    email: OptionalEmail = None
    faculty: OptionalText255 = None
    class_name: OptionalText100 = None
    course_year: OptionalText20 = None
    status: StudentStatus | None = None


class StudentOut(BaseModel):
    """Không bao giờ chứa CCCD đầy đủ."""

    id: int
    mssv: str
    full_name: str
    card_uid: str | None
    cccd_masked: str | None
    email: str | None
    faculty: str | None
    class_name: str | None
    course_year: str | None
    status: StudentStatus
    created_at: datetime

    @classmethod
    def from_student(cls, student) -> "StudentOut":
        return cls(
            id=student.id,
            mssv=student.mssv,
            full_name=student.full_name,
            card_uid=student.card_uid,
            cccd_masked=mask_last4(student.cccd_last4),
            email=student.email,
            faculty=student.faculty,
            class_name=student.class_name,
            course_year=student.course_year,
            status=student.status,
            created_at=student.created_at,
        )


class StudentPage(BaseModel):
    items: list[StudentOut]
    total: int
    page: int
    page_size: int


class CccdOut(BaseModel):
    cccd: str


class ImportRowIssue(BaseModel):
    row: int
    mssv: str | None
    errors: list[str]
    warnings: list[str]


class ImportPreviewRow(BaseModel):
    row: int
    action: str
    mssv: str
    full_name: str
    card_uid: str | None
    cccd_masked: str | None
    class_name: str | None
    status: str


class ImportResultOut(BaseModel):
    dry_run: bool
    total_rows: int
    created: int
    updated: int
    error_rows: int
    warning_rows: int
    columns: dict[str, str]
    ignored_columns: list[str]
    issues: list[ImportRowIssue]
    preview: list[ImportPreviewRow]


class DeviceCreate(BaseModel):
    # Buffer topic của firmware là 64 byte nên DEVICE_ID tối đa 37 ký tự
    device_id: Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,37}$")]
    name: RequiredText255


class DeviceUpdate(BaseModel):
    name: RequiredText255


class DeviceAssign(BaseModel):
    room_id: int | None


class DeviceOut(BaseModel):
    id: int
    device_id: str
    name: str
    assigned_room_id: int | None
    assigned_room_name: str | None
    last_seen: datetime | None
    fw_version: str | None
    is_online: bool

    @classmethod
    def from_device(cls, device) -> "DeviceOut":
        return cls(
            id=device.id,
            device_id=device.device_id,
            name=device.name,
            assigned_room_id=device.assigned_room_id,
            assigned_room_name=device.assigned_room.room_name if device.assigned_room else None,
            last_seen=device.last_seen,
            fw_version=device.fw_version,
            is_online=is_online(device.last_seen),
        )


class RoomIn(BaseModel):
    room_name: RequiredText255
    subject: RequiredText255
    exam_date: date
    start_time: time
    end_time: time

    @model_validator(mode="after")
    def end_after_start(self) -> "RoomIn":
        if self.end_time <= self.start_time:
            raise ValueError("Giờ kết thúc phải sau giờ bắt đầu")
        return self


class RoomOut(BaseModel):
    id: int
    room_name: str
    subject: str
    exam_date: date
    start_time: time
    end_time: time
    is_open: bool
    total_students: int
    present_count: int
    device_count: int

    @classmethod
    def from_room(cls, room, total_students: int, present_count: int, device_count: int) -> "RoomOut":
        return cls(
            id=room.id,
            room_name=room.room_name,
            subject=room.subject,
            exam_date=room.exam_date,
            start_time=room.start_time,
            end_time=room.end_time,
            is_open=room.is_open,
            total_students=total_students,
            present_count=present_count,
            device_count=device_count,
        )


class RoomStudentOut(BaseModel):
    mssv: str
    full_name: str
    class_name: str | None
    status: StudentStatus
    attendance_status: AttendanceStatus
    checked_in_at: datetime | None
    check_in_method: str | None
    check_in_device: str | None

    @classmethod
    def from_entry(cls, entry) -> "RoomStudentOut":
        return cls(
            mssv=entry.student.mssv,
            full_name=entry.student.full_name,
            class_name=entry.student.class_name,
            status=entry.student.status,
            attendance_status=entry.attendance_status,
            checked_in_at=entry.checked_in_at,
            check_in_method=entry.check_in_method,
            check_in_device=entry.check_in_device.name if entry.check_in_device else None,
        )


class RoomStudentsAdd(BaseModel):
    mssv: Annotated[list[str], Field(min_length=1, max_length=2000)]


class RoomStudentsAddResult(BaseModel):
    added: list[str] = Field(default_factory=list)
    already_in_room: list[str] = Field(default_factory=list)
    not_found: list[str] = Field(default_factory=list)


class ScanLogOut(BaseModel):
    id: int
    device_id: str
    room_id: int | None
    room_name: str | None
    scan_type: str
    identifier: str | None
    mssv: str | None
    full_name: str | None
    result: str
    reason: str | None
    scanned_at: datetime

    @classmethod
    def from_log(cls, log) -> "ScanLogOut":
        return cls(
            id=log.id,
            device_id=log.device_id,
            room_id=log.room_id,
            room_name=log.room.room_name if log.room else None,
            scan_type=log.scan_type,
            identifier=log.identifier_masked,
            mssv=log.student.mssv if log.student else None,
            full_name=log.student.full_name if log.student else None,
            result=log.result,
            reason=log.reason,
            scanned_at=log.scanned_at,
        )


class ScanLogPage(BaseModel):
    items: list[ScanLogOut]
    total: int
    page: int
    page_size: int


class HourlyScans(BaseModel):
    hour: str
    accepted: int
    denied: int


class ScanTypeCount(BaseModel):
    scan_type: str
    count: int


class DeniedReasonCount(BaseModel):
    reason: str | None
    count: int


class OpenRoomSummary(BaseModel):
    id: int
    room_name: str
    subject: str
    present_count: int
    total_students: int


class DashboardStats(BaseModel):
    students_total: int
    rooms_today: int
    rooms_open: int
    devices_total: int
    devices_online: int
    scans_today: int
    accepted_today: int
    denied_today: int
    present_today: int
    enrolled_today: int
    scans_by_hour: list[HourlyScans]
    scans_by_type: list[ScanTypeCount]
    denied_by_reason: list[DeniedReasonCount]
    open_rooms: list[OpenRoomSummary]
    recent_scans: list[ScanLogOut]
