"""Logic điểm danh: xử lý một lượt quét và heartbeat từ thiết bị.

Không phụ thuộc MQTT hay WebSocket: nhận dữ liệu, trả về nội dung phản hồi và các sự kiện
để nơi gọi gửi đi. Không bao giờ ghi chuỗi QR thô hay CCCD đầy đủ vào log hoặc database.
"""
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .clock import utc_now
from .identifiers import (
    KIND_CCCD,
    KIND_MSSV,
    KIND_UID,
    Identifier,
    is_valid_card_uid,
    is_valid_cccd,
    normalize_card_uid,
    normalize_name,
    parse_qr,
)
from .models import AttendanceStatus, Device, ExamRoom, ExamRoomStudent, ScanLog, Student, StudentStatus
from .pii import cccd_lookup_hash, mask_cccd

log = logging.getLogger(__name__)

CHANNEL_RFID = "rfid"
CHANNEL_QR = "qr"
CHANNEL_CCCD = "cccd"
SCAN_CHANNELS = (CHANNEL_RFID, CHANNEL_QR, CHANNEL_CCCD)

SCAN_TYPE_RFID = "rfid"
SCAN_TYPE_QR = "qr"
SCAN_TYPE_CCCD = "cccd"

RESULT_ACCEPTED = "accepted"
RESULT_DENIED = "denied"

REASON_DEVICE_NOT_ASSIGNED = "Device not assigned"
REASON_ROOM_CLOSED = "Room closed"
REASON_NOT_FOUND = "Not found"
REASON_STUDENT_BLOCKED = "Student blocked"
REASON_NOT_IN_ROOM = "Not in room"
REASON_SERVER_ERROR = "Server error"

ONLINE_WINDOW = timedelta(seconds=90)
_MAX_UINT32 = 2**32 - 1
_MAX_FW_VERSION_LENGTH = 32


@dataclass
class ScanOutcome:
    reply: dict
    events: list[dict] = field(default_factory=list)


def is_online(last_seen: datetime | None, now: datetime | None = None) -> bool:
    if last_seen is None:
        return False
    return (now or utc_now()) - last_seen <= ONLINE_WINDOW


def valid_req_id(data: dict | None) -> int | None:
    """req_id là tùy chọn. Giá trị không hợp lệ được coi như không có."""
    req_id = data.get("req_id") if data else None
    if isinstance(req_id, bool) or not isinstance(req_id, int) or not 0 < req_id <= _MAX_UINT32:
        return None
    return req_id


def denied_reply(reason: str, req_id: int | None = None) -> dict:
    reply = {"action": "verify_result", "status": RESULT_DENIED, "message": reason}
    if req_id is not None:
        reply["req_id"] = req_id
    return reply


def accepted_reply(student: Student, req_id: int | None = None) -> dict:
    reply = {
        "action": "verify_result",
        "status": RESULT_ACCEPTED,
        "mssv": student.mssv,
        "name": normalize_name(student.full_name),
    }
    if req_id is not None:
        reply["req_id"] = req_id
    return reply


def _text_field(data: dict | None, name: str) -> str:
    value = data.get(name) if data else None
    return value if isinstance(value, str) else ""


def parse_identifier(channel: str, data: dict | None) -> Identifier | None:
    if channel == CHANNEL_RFID:
        uid = normalize_card_uid(_text_field(data, "uid"))
        return Identifier(KIND_UID, uid) if is_valid_card_uid(uid) else None
    if channel == CHANNEL_CCCD:
        cccd = _text_field(data, "cccd").strip()
        return Identifier(KIND_CCCD, cccd) if is_valid_cccd(cccd) else None
    # Topic qr: parse_qr tự nhận ra chuỗi CCCD nếu bị gửi nhầm vào đây
    return parse_qr(_text_field(data, "qr_data"))


def _scan_type(channel: str, identifier: Identifier | None) -> str:
    if identifier is not None and identifier.kind == KIND_CCCD:
        return SCAN_TYPE_CCCD
    return {CHANNEL_RFID: SCAN_TYPE_RFID, CHANNEL_CCCD: SCAN_TYPE_CCCD}.get(channel, SCAN_TYPE_QR)


def _masked_identifier(identifier: Identifier | None) -> str | None:
    if identifier is None:
        return None
    return mask_cccd(identifier.value) if identifier.kind == KIND_CCCD else identifier.value


def _find_student(db: Session, identifier: Identifier) -> Student | None:
    if identifier.kind == KIND_UID:
        condition = Student.card_uid == identifier.value
    elif identifier.kind == KIND_MSSV:
        condition = Student.mssv == identifier.value
    else:
        condition = Student.cccd_hash == cccd_lookup_hash(identifier.value)
    return db.scalar(select(Student).where(condition))


def _check_in(db: Session, entry: ExamRoomStudent, device: Device, scan_type: str, now: datetime) -> bool:
    """Điểm danh. Quét lại không ghi đè thời điểm đầu tiên. Trả về True nếu là lần đầu."""
    updated = db.execute(
        update(ExamRoomStudent)
        .where(
            ExamRoomStudent.id == entry.id,
            ExamRoomStudent.attendance_status == AttendanceStatus.PENDING,
        )
        .values(
            attendance_status=AttendanceStatus.PRESENT,
            checked_in_at=now,
            check_in_device_id=device.id,
            check_in_method=scan_type,
        )
    )
    db.refresh(entry)
    return updated.rowcount == 1


def _scan_event(scan_log: ScanLog, student: Student | None, room: ExamRoom | None) -> dict:
    return {
        "event": "scan",
        "room_id": scan_log.room_id,
        "scan": {
            "id": scan_log.id,
            "device_id": scan_log.device_id,
            "scan_type": scan_log.scan_type,
            "identifier": scan_log.identifier_masked,
            "mssv": student.mssv if student else None,
            "full_name": student.full_name if student else None,
            "room_name": room.room_name if room else None,
            "result": scan_log.result,
            "reason": scan_log.reason,
            "scanned_at": scan_log.scanned_at.isoformat(),
        },
    }


def handle_scan(db: Session, device_id: str, channel: str, data: dict | None) -> ScanOutcome:
    """Xử lý một lượt quét. Luôn trả về nội dung phản hồi cho thiết bị."""
    now = utc_now()
    req_id = valid_req_id(data)
    identifier = parse_identifier(channel, data)
    scan_type = _scan_type(channel, identifier)

    device = db.scalar(select(Device).where(Device.device_id == device_id))
    room = device.assigned_room if device else None

    student = None
    entry = None
    if room is None:
        reason = REASON_DEVICE_NOT_ASSIGNED
    elif not room.is_open:
        reason = REASON_ROOM_CLOSED
    else:
        student = _find_student(db, identifier) if identifier else None
        if student is None:
            reason = REASON_NOT_FOUND
        elif student.status == StudentStatus.BLOCKED:
            reason = REASON_STUDENT_BLOCKED
        else:
            entry = db.scalar(
                select(ExamRoomStudent).where(
                    ExamRoomStudent.room_id == room.id, ExamRoomStudent.student_id == student.id
                )
            )
            reason = None if entry else REASON_NOT_IN_ROOM

    first_check_in = False
    if entry is not None:
        first_check_in = _check_in(db, entry, device, scan_type, now)

    scan_log = ScanLog(
        device_id=device_id,
        room_id=room.id if room else None,
        scan_type=scan_type,
        identifier_masked=_masked_identifier(identifier),
        student_id=student.id if student else None,
        result=RESULT_ACCEPTED if entry else RESULT_DENIED,
        reason=reason,
        scanned_at=now,
    )
    db.add(scan_log)
    db.commit()

    log.info(
        "[%s] %s %s: %s%s",
        device_id,
        scan_type,
        scan_log.identifier_masked or "khong hop le",
        scan_log.result,
        f" ({reason})" if reason else "",
    )

    events = [_scan_event(scan_log, student, room)]
    if first_check_in:
        events.append(
            {
                "event": "student_checked_in",
                "room_id": room.id,
                "mssv": student.mssv,
                "full_name": student.full_name,
                "attendance_status": entry.attendance_status.value,
                "checked_in_at": entry.checked_in_at.isoformat(),
                "check_in_method": entry.check_in_method,
                "check_in_device": device.name,
            }
        )
    reply = accepted_reply(student, req_id) if entry else denied_reply(reason, req_id)
    return ScanOutcome(reply=reply, events=events)


def handle_heartbeat(db: Session, device_id: str, data: dict | None) -> bool:
    """Cập nhật last_seen. Trả về False nếu thiết bị chưa được đăng ký."""
    device = db.scalar(select(Device).where(Device.device_id == device_id))
    if device is None:
        return False
    device.last_seen = utc_now()
    firmware = _text_field(data, "fw").strip()[:_MAX_FW_VERSION_LENGTH]
    if firmware:
        device.fw_version = firmware
    db.commit()
    return True
