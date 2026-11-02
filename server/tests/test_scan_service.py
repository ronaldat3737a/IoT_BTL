"""Logic điểm danh, theo đúng giao tiếp MQTT trong CLAUDE.md."""
import unicodedata
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.clock import utc_now
from app.models import AttendanceStatus, ExamRoomStudent, ScanLog, StudentStatus
from app.scan_service import handle_heartbeat, handle_scan, is_online

from .factories import (
    DEVICE_ID,
    FAKE_CCCD,
    FAKE_MSSV,
    FAKE_NAME,
    FAKE_UID,
    add_to_room,
    make_device,
    make_room,
    make_student,
)

ACCEPTED = {"action": "verify_result", "status": "accepted", "mssv": FAKE_MSSV, "name": FAKE_NAME}
HUST_LINK = f"https://ctsv.hust.edu.vn/#/card/{FAKE_MSSV}/Nguyen_Van_An"
CCCD_QR = f"{FAKE_CCCD}|123456789|Nguyễn Văn An|01012000|Nam|Số 1 Đường Giả, Hà Nội|01012021"

SCANS = [
    ("rfid", {"uid": FAKE_UID}, "rfid"),
    ("rfid", {"uid": "0a 1b 2c 3d 4e 5f"}, "rfid"),
    ("qr", {"qr_data": FAKE_MSSV}, "qr"),
    ("qr", {"qr_data": HUST_LINK}, "qr"),
    ("cccd", {"cccd": FAKE_CCCD}, "cccd"),
    ("qr", {"qr_data": FAKE_CCCD}, "cccd"),
    ("qr", {"qr_data": CCCD_QR}, "cccd"),
]


def denied(message):
    return {"action": "verify_result", "status": "denied", "message": message}


@pytest.fixture
def ready(db):
    """Phòng đang mở, thiết bị đã gán, sinh viên đã ở trong phòng."""
    room = make_room(db)
    make_device(db, room)
    student = make_student(db)
    entry = add_to_room(db, room, student)
    return room, student, entry


@pytest.mark.parametrize("channel, data, scan_type", SCANS)
def test_any_identifier_of_the_student_is_accepted(db, ready, channel, data, scan_type):
    room, student, entry = ready

    outcome = handle_scan(db, DEVICE_ID, channel, data)

    assert outcome.reply == ACCEPTED
    db.refresh(entry)
    assert entry.attendance_status == AttendanceStatus.PRESENT
    assert entry.check_in_method == scan_type
    log = db.scalar(select(ScanLog))
    assert (log.scan_type, log.result, log.reason) == (scan_type, "accepted", None)
    assert log.student_id == student.id


@pytest.mark.parametrize("channel, data, scan_type", SCANS)
def test_unregistered_device_is_answered(db, channel, data, scan_type):
    outcome = handle_scan(db, "toolhub_kiosk_unknown", channel, data)

    assert outcome.reply == denied("Device not assigned")
    assert db.scalar(select(ScanLog)).scan_type == scan_type


def test_registered_device_without_room_is_answered(db):
    make_device(db)
    make_student(db)

    assert handle_scan(db, DEVICE_ID, "rfid", {"uid": FAKE_UID}).reply == denied("Device not assigned")


def test_closed_room_is_denied_even_for_enrolled_student(db):
    room = make_room(db, is_open=False)
    make_device(db, room)
    entry = add_to_room(db, room, make_student(db))

    assert handle_scan(db, DEVICE_ID, "rfid", {"uid": FAKE_UID}).reply == denied("Room closed")
    db.refresh(entry)
    assert entry.attendance_status == AttendanceStatus.PENDING


@pytest.mark.parametrize(
    "channel, data",
    [
        ("rfid", {"uid": "FFFFFFFF"}),
        ("qr", {"qr_data": "20999999"}),
        ("cccd", {"cccd": "079200000999"}),
        # Dữ liệu sai định dạng vẫn được trả lời
        ("rfid", {"uid": "khong-phai-hex"}),
        ("rfid", {}),
        ("rfid", None),
        ("rfid", {"uid": 123}),
        ("qr", {"qr_data": "noi dung la"}),
        ("cccd", {"cccd": "123"}),
    ],
)
def test_unknown_or_malformed_identifier_is_not_found(db, channel, data):
    make_device(db, make_room(db))

    assert handle_scan(db, DEVICE_ID, channel, data).reply == denied("Not found")


def test_blocked_student_is_denied_and_not_checked_in(db):
    room = make_room(db)
    make_device(db, room)
    entry = add_to_room(db, room, make_student(db, status=StudentStatus.BLOCKED))

    assert handle_scan(db, DEVICE_ID, "qr", {"qr_data": FAKE_MSSV}).reply == denied("Student blocked")
    db.refresh(entry)
    assert entry.attendance_status == AttendanceStatus.PENDING


def test_student_outside_room_is_denied(db):
    make_device(db, make_room(db))
    make_student(db)

    assert handle_scan(db, DEVICE_ID, "qr", {"qr_data": FAKE_MSSV}).reply == denied("Not in room")


def test_student_of_another_room_is_denied(db):
    make_device(db, make_room(db))
    add_to_room(db, make_room(db, room_name="Phòng khác"), make_student(db))

    assert handle_scan(db, DEVICE_ID, "qr", {"qr_data": FAKE_MSSV}).reply == denied("Not in room")


def test_rescan_is_accepted_and_keeps_first_check_in_time(db, ready):
    _, _, entry = ready

    first = handle_scan(db, DEVICE_ID, "rfid", {"uid": FAKE_UID})
    db.refresh(entry)
    first_time = entry.checked_in_at

    second = handle_scan(db, DEVICE_ID, "qr", {"qr_data": FAKE_MSSV})
    db.refresh(entry)

    assert second.reply == ACCEPTED
    assert entry.checked_in_at == first_time
    assert entry.check_in_method == "rfid"
    assert [e["event"] for e in first.events] == ["scan", "student_checked_in"]
    assert [e["event"] for e in second.events] == ["scan"]
    assert len(db.scalars(select(ScanLog)).all()) == 2


@pytest.mark.parametrize(
    "req_id, echoed", [(7, 7), (2**32 - 1, 2**32 - 1), (0, None), (-1, None), ("7", None), (True, None), (2**32, None)]
)
def test_req_id_is_echoed_only_when_valid(db, ready, req_id, echoed):
    accepted = handle_scan(db, DEVICE_ID, "rfid", {"uid": FAKE_UID, "req_id": req_id})
    denied_scan = handle_scan(db, DEVICE_ID, "rfid", {"uid": "FFFFFFFF", "req_id": req_id})

    assert accepted.reply.get("req_id") == echoed
    assert denied_scan.reply.get("req_id") == echoed


def test_reply_has_no_req_id_key_when_device_did_not_send_one(db, ready):
    assert "req_id" not in handle_scan(db, DEVICE_ID, "rfid", {"uid": FAKE_UID}).reply


def test_name_in_reply_uses_composed_vietnamese(db):
    room = make_room(db)
    make_device(db, room)
    decomposed = unicodedata.normalize("NFD", "Phạm Thị Thảo")
    add_to_room(db, room, make_student(db, full_name=decomposed))

    reply = handle_scan(db, DEVICE_ID, "qr", {"qr_data": FAKE_MSSV}).reply

    assert reply["name"] == unicodedata.normalize("NFC", "Phạm Thị Thảo")


@pytest.mark.parametrize("channel, data", [("cccd", {"cccd": FAKE_CCCD}), ("qr", {"qr_data": CCCD_QR})])
def test_cccd_and_personal_data_never_reach_logs_or_events(db, ready, channel, data, caplog):
    caplog.set_level("INFO")

    outcome = handle_scan(db, DEVICE_ID, channel, data)

    log = db.scalar(select(ScanLog))
    assert log.identifier_masked == "********0123"
    stored = repr((log.identifier_masked, log.reason, log.result, log.scan_type))
    everything = stored + repr(outcome.events) + repr(outcome.reply) + caplog.text
    assert FAKE_CCCD not in everything
    assert "Đường Giả" not in everything
    assert "01012000" not in everything


def test_invalid_qr_content_is_not_stored(db):
    make_device(db, make_room(db))

    handle_scan(db, DEVICE_ID, "qr", {"qr_data": "noi dung ca nhan bat ky"})

    assert db.scalar(select(ScanLog)).identifier_masked is None


def test_uid_is_kept_so_teacher_can_register_a_new_card(db):
    make_device(db, make_room(db))

    handle_scan(db, DEVICE_ID, "rfid", {"uid": "ab cd ef 12"})

    assert db.scalar(select(ScanLog)).identifier_masked == "ABCDEF12"


def test_checked_in_event_has_details_for_room_page(db, ready):
    room, _, _ = ready

    event = handle_scan(db, DEVICE_ID, "cccd", {"cccd": FAKE_CCCD}).events[1]

    assert event["event"] == "student_checked_in"
    assert event["room_id"] == room.id
    assert event["mssv"] == FAKE_MSSV
    assert event["check_in_method"] == "cccd"
    assert event["check_in_device"] == "Kiosk thử"


def test_heartbeat_updates_last_seen_and_firmware(db):
    device = make_device(db)

    assert handle_heartbeat(db, DEVICE_ID, {"fw": "3.0"}) is True
    db.refresh(device)

    assert is_online(device.last_seen)
    assert device.fw_version == "3.0"


def test_heartbeat_without_firmware_keeps_old_version(db):
    device = make_device(db)
    handle_heartbeat(db, DEVICE_ID, {"fw": "3.0"})

    handle_heartbeat(db, DEVICE_ID, None)
    db.refresh(device)

    assert device.fw_version == "3.0"


def test_heartbeat_of_unregistered_device_is_ignored(db):
    assert handle_heartbeat(db, "toolhub_kiosk_unknown", {"fw": "3.0"}) is False


def test_online_window_is_90_seconds():
    now = utc_now()

    assert is_online(now - timedelta(seconds=90), now) is True
    assert is_online(now - timedelta(seconds=91), now) is False
    assert is_online(None, now) is False


def test_student_entry_count_stays_one_after_many_scans(db, ready):
    for _ in range(3):
        handle_scan(db, DEVICE_ID, "rfid", {"uid": FAKE_UID})

    assert len(db.scalars(select(ExamRoomStudent)).all()) == 1
