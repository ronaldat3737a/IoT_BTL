from datetime import datetime, timedelta

from app.clock import LOCAL_TZ, local_today, utc_now
from app.models import ScanLog
from app.scan_service import handle_scan

from .factories import (
    DEVICE_ID,
    FAKE_CCCD,
    FAKE_MSSV,
    FAKE_UID,
    add_to_room,
    make_device,
    make_room,
    make_student,
)


def seed_scans(db):
    room = make_room(db, exam_date=local_today())
    make_device(db, room)
    add_to_room(db, room, make_student(db))
    add_to_room(db, room, make_student(db, mssv="20210002", card_uid=None, cccd=None))
    handle_scan(db, DEVICE_ID, "rfid", {"uid": FAKE_UID})
    handle_scan(db, DEVICE_ID, "qr", {"qr_data": FAKE_MSSV})
    handle_scan(db, DEVICE_ID, "cccd", {"cccd": FAKE_CCCD})
    handle_scan(db, DEVICE_ID, "rfid", {"uid": "FFFFFFFF"})
    return room


def test_scan_log_routes_require_login(anonymous_client):
    assert anonymous_client.get("/api/scan-logs").status_code == 401
    assert anonymous_client.get("/api/dashboard/stats").status_code == 401


def test_scan_logs_show_type_result_and_time_newest_first(client, db):
    seed_scans(db)

    body = client.get("/api/scan-logs").json()

    assert body["total"] == 4
    newest = body["items"][0]
    assert newest["scan_type"] == "rfid"
    assert newest["result"] == "denied"
    assert newest["reason"] == "Not found"
    assert newest["identifier"] == "FFFFFFFF"
    assert newest["mssv"] is None
    assert body["items"][1]["scan_type"] == "cccd"
    assert body["items"][1]["identifier"] == "********0123"
    assert body["items"][1]["full_name"] == "Nguyễn Văn An"


def test_scan_logs_never_contain_full_cccd(client, db):
    seed_scans(db)

    assert FAKE_CCCD not in client.get("/api/scan-logs").text
    assert FAKE_CCCD not in client.get("/api/dashboard/stats").text


def test_scan_log_filters(client, db):
    room = seed_scans(db)

    def total(**params):
        return client.get("/api/scan-logs", params=params).json()["total"]

    assert total(scan_type="cccd") == 1
    assert total(result="denied") == 1
    assert total(result="accepted", scan_type="rfid") == 1
    assert total(room_id=room.id) == 4
    assert total(room_id=room.id + 1) == 0
    assert total(device_id=DEVICE_ID) == 4
    assert total(device_id="khac") == 0
    assert total(date_from=local_today().isoformat(), date_to=local_today().isoformat()) == 4
    assert total(date_to=(local_today() - timedelta(days=1)).isoformat()) == 0
    assert client.get("/api/scan-logs", params={"scan_type": "nfc"}).status_code == 422


def test_scan_log_date_filter_uses_vietnam_day(client, db):
    # 23:30 ngày 02/11 giờ Việt Nam vẫn thuộc ngày 02/11, dù là 16:30 UTC
    db.add(
        ScanLog(
            device_id=DEVICE_ID,
            scan_type="qr",
            result="denied",
            reason="Not found",
            scanned_at=datetime(2026, 11, 2, 23, 30, tzinfo=LOCAL_TZ),
        )
    )
    db.commit()

    def total(day):
        return client.get("/api/scan-logs", params={"date_from": day, "date_to": day}).json()["total"]

    assert total("2026-11-02") == 1
    assert total("2026-11-03") == 0


def test_scan_log_pagination(client, db):
    seed_scans(db)

    page = client.get("/api/scan-logs", params={"page": 2, "page_size": 3}).json()

    assert page["total"] == 4
    assert len(page["items"]) == 1


def test_dashboard_counts(client, db):
    room = seed_scans(db)
    make_device(db, device_id="toolhub_kiosk_2")

    stats = client.get("/api/dashboard/stats").json()

    assert stats["students_total"] == 2
    assert stats["rooms_today"] == 1
    assert stats["rooms_open"] == 1
    assert stats["devices_total"] == 2
    assert stats["devices_online"] == 0
    assert stats["scans_today"] == 4
    assert stats["accepted_today"] == 3
    assert stats["denied_today"] == 1
    assert stats["present_today"] == 1
    assert stats["enrolled_today"] == 2
    assert {row["scan_type"]: row["count"] for row in stats["scans_by_type"]} == {"rfid": 2, "qr": 1, "cccd": 1}
    assert stats["denied_by_reason"] == [{"reason": "Not found", "count": 1}]
    assert stats["open_rooms"] == [
        {"id": room.id, "room_name": room.room_name, "subject": "IoT", "present_count": 1, "total_students": 2}
    ]
    assert len(stats["recent_scans"]) == 4
    assert sum(row["accepted"] + row["denied"] for row in stats["scans_by_hour"]) == 4


def test_dashboard_scans_are_grouped_by_vietnam_hour(client, db):
    db.add(
        ScanLog(
            device_id=DEVICE_ID,
            scan_type="qr",
            result="accepted",
            scanned_at=datetime.combine(local_today(), datetime.min.time(), LOCAL_TZ) + timedelta(hours=8, minutes=15),
        )
    )
    db.commit()

    stats = client.get("/api/dashboard/stats").json()

    assert stats["scans_by_hour"] == [{"hour": "08:00", "accepted": 1, "denied": 0}]


def test_dashboard_ignores_scans_from_other_days(client, db):
    db.add(
        ScanLog(
            device_id=DEVICE_ID,
            scan_type="qr",
            result="accepted",
            scanned_at=utc_now() - timedelta(days=2),
        )
    )
    db.commit()

    stats = client.get("/api/dashboard/stats").json()

    assert stats["scans_today"] == 0
    assert stats["scans_by_hour"] == []
    assert len(stats["recent_scans"]) == 1


def test_dashboard_works_on_empty_database(client):
    stats = client.get("/api/dashboard/stats").json()

    assert stats["scans_today"] == 0
    assert stats["open_rooms"] == []
    assert stats["recent_scans"] == []
