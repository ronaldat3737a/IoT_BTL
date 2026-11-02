from datetime import date

from sqlalchemy import select

from app.models import Device, ExamRoom, ExamRoomStudent, ScanLog, Student
from app.scan_service import handle_scan

from .factories import DEVICE_ID, FAKE_MSSV, add_to_room, make_device, make_room, make_student

ROOM = {
    "room_name": "Phòng D3-101",
    "subject": "IoT",
    "exam_date": "2026-11-03",
    "start_time": "08:00:00",
    "end_time": "10:00:00",
}


def test_room_routes_require_login(anonymous_client):
    assert anonymous_client.get("/api/exam-rooms").status_code == 401
    assert anonymous_client.post("/api/exam-rooms", json=ROOM).status_code == 401
    assert anonymous_client.post("/api/exam-rooms/1/open").status_code == 401
    assert anonymous_client.get("/api/exam-rooms/1/students").status_code == 401


def test_new_room_starts_closed(client):
    created = client.post("/api/exam-rooms", json=ROOM)

    assert created.status_code == 201
    assert created.json()["is_open"] is False
    assert created.json()["total_students"] == 0


def test_rejects_room_ending_before_start_and_blank_name(client):
    assert client.post("/api/exam-rooms", json={**ROOM, "end_time": "07:00:00"}).status_code == 422
    assert client.post("/api/exam-rooms", json={**ROOM, "end_time": "08:00:00"}).status_code == 422
    assert client.post("/api/exam-rooms", json={**ROOM, "room_name": "  "}).status_code == 422


def test_open_and_close_controls_whether_scans_are_accepted(client, db):
    room_id = client.post("/api/exam-rooms", json=ROOM).json()["id"]
    room = db.get(ExamRoom, room_id)
    make_device(db, room)
    add_to_room(db, room, make_student(db))

    def scan():
        db.expire_all()
        return handle_scan(db, DEVICE_ID, "qr", {"qr_data": FAKE_MSSV}).reply

    assert scan()["message"] == "Room closed"
    assert client.post(f"/api/exam-rooms/{room_id}/open").json()["is_open"] is True
    assert scan()["status"] == "accepted"
    assert client.post(f"/api/exam-rooms/{room_id}/close").json()["is_open"] is False
    assert scan()["message"] == "Room closed"


def test_add_students_reports_each_outcome(client, db):
    room = make_room(db)
    make_student(db)
    make_student(db, mssv="20210002", card_uid=None, cccd=None)
    client.post(f"/api/exam-rooms/{room.id}/students", json={"mssv": ["20210002"]})

    result = client.post(
        f"/api/exam-rooms/{room.id}/students",
        json={"mssv": [FAKE_MSSV, FAKE_MSSV, "20210002", "20999999"]},
    )

    assert result.status_code == 200
    assert result.json() == {
        "added": [FAKE_MSSV],
        "already_in_room": ["20210002"],
        "not_found": ["20999999"],
    }
    assert len(db.scalars(select(ExamRoomStudent)).all()) == 2


def test_room_student_list_shows_attendance_without_cccd(client, db):
    room = make_room(db)
    make_device(db, room)
    student = make_student(db)
    add_to_room(db, room, student)
    add_to_room(db, room, make_student(db, mssv="20210002", full_name="Trần Bình", card_uid=None, cccd=None))
    handle_scan(db, DEVICE_ID, "cccd", {"cccd": "001200000123"})

    response = client.get(f"/api/exam-rooms/{room.id}/students")

    assert response.status_code == 200
    first, second = response.json()
    assert first["mssv"] == FAKE_MSSV
    assert first["attendance_status"] == "PRESENT"
    assert first["check_in_method"] == "cccd"
    assert first["check_in_device"] == "Kiosk thử"
    assert first["checked_in_at"] is not None
    assert second["attendance_status"] == "PENDING"
    assert "001200000123" not in response.text
    assert "cccd_encrypted" not in response.text


def test_room_counts(client, db):
    room = make_room(db)
    make_device(db, room)
    add_to_room(db, room, make_student(db))
    add_to_room(db, room, make_student(db, mssv="20210002", card_uid=None, cccd=None))
    handle_scan(db, DEVICE_ID, "qr", {"qr_data": FAKE_MSSV})

    body = client.get(f"/api/exam-rooms/{room.id}").json()

    assert (body["total_students"], body["present_count"], body["device_count"]) == (2, 1, 1)
    assert client.get("/api/exam-rooms").json()[0]["present_count"] == 1


def test_filter_rooms_by_date_and_open_state(client, db):
    make_room(db, room_name="Hôm nay mở")
    make_room(db, room_name="Hôm nay đóng", is_open=False)
    make_room(db, room_name="Khác ngày", exam_date=date(2026, 12, 1))

    def names(**params):
        return {room["room_name"] for room in client.get("/api/exam-rooms", params=params).json()}

    assert names(exam_date="2026-11-03") == {"Hôm nay mở", "Hôm nay đóng"}
    assert names(is_open="true") == {"Hôm nay mở", "Khác ngày"}


def test_update_room(client, db):
    room = make_room(db)

    response = client.put(f"/api/exam-rooms/{room.id}", json={**ROOM, "room_name": "Phòng mới"})

    assert response.json()["room_name"] == "Phòng mới"
    assert client.put("/api/exam-rooms/999", json=ROOM).status_code == 404


def test_remove_student_from_room(client, db):
    room = make_room(db)
    add_to_room(db, room, make_student(db))

    assert client.delete(f"/api/exam-rooms/{room.id}/students/{FAKE_MSSV}").status_code == 204
    assert client.delete(f"/api/exam-rooms/{room.id}/students/{FAKE_MSSV}").status_code == 404
    assert db.scalar(select(Student)) is not None


def test_delete_room_keeps_students_devices_and_scan_logs(client, db):
    room = make_room(db)
    device = make_device(db, room)
    add_to_room(db, room, make_student(db))
    handle_scan(db, DEVICE_ID, "qr", {"qr_data": FAKE_MSSV})

    assert client.delete(f"/api/exam-rooms/{room.id}").status_code == 204

    db.expire_all()
    assert db.scalars(select(ExamRoomStudent)).all() == []
    assert db.scalar(select(Student)) is not None
    assert db.get(Device, device.id).assigned_room_id is None
    log = db.scalar(select(ScanLog))
    assert log.room_id is None
    assert log.result == "accepted"


def test_delete_student_removes_room_entry_but_keeps_scan_log(client, db):
    room = make_room(db)
    make_device(db, room)
    add_to_room(db, room, make_student(db))
    handle_scan(db, DEVICE_ID, "qr", {"qr_data": FAKE_MSSV})

    assert client.delete(f"/api/students/{FAKE_MSSV}").status_code == 204

    db.expire_all()
    assert db.scalars(select(ExamRoomStudent)).all() == []
    assert db.scalar(select(ScanLog)).student_id is None
