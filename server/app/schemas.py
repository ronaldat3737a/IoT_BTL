"""Dữ liệu vào và ra của API."""
import re
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field

from .identifiers import (
    is_valid_card_uid,
    is_valid_cccd,
    is_valid_mssv,
    normalize_card_uid,
    normalize_name,
)
from .models import StudentStatus
from .pii import mask_last4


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
OptionalText255 = Annotated[str | None, BeforeValidator(_blank_to_none), Field(max_length=255)]
OptionalText100 = Annotated[str | None, BeforeValidator(_blank_to_none), Field(max_length=100)]
OptionalText20 = Annotated[str | None, BeforeValidator(_blank_to_none), Field(max_length=20)]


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
