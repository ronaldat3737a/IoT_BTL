from datetime import timedelta

import pytest

from app.clock import utc_now
from app.device_monitor import DeviceMonitor
from app.database import get_session_factory
from app.models import Device

from .factories import DEVICE_ID, make_device, make_room


def test_device_routes_require_login(anonymous_client):
    assert anonymous_client.get("/api/devices").status_code == 401
    assert anonymous_client.post("/api/devices", json={}).status_code == 401
    assert anonymous_client.put("/api/devices/1/room", json={"room_id": None}).status_code == 401


def test_add_device_then_list_shows_offline(client):
    created = client.post("/api/devices", json={"device_id": DEVICE_ID, "name": "Kiosk cửa A"})

    assert created.status_code == 201
    body = client.get("/api/devices").json()[0]
    assert body["device_id"] == DEVICE_ID
    assert body["is_online"] is False
    assert body["assigned_room_id"] is None


@pytest.mark.parametrize("device_id", ["", "co dau cach", "co/gach", "x" * 38, "a+b", "a#b"])
def test_rejects_device_id_that_breaks_topics(client, device_id):
    response = client.post("/api/devices", json={"device_id": device_id, "name": "Kiosk"})

    assert response.status_code == 422


def test_rejects_duplicate_device_id(client):
    client.post("/api/devices", json={"device_id": DEVICE_ID, "name": "A"})

    assert client.post("/api/devices", json={"device_id": DEVICE_ID, "name": "B"}).status_code == 409


def test_online_comes_from_last_heartbeat_within_90_seconds(client, db):
    device = make_device(db)

    device.last_seen = utc_now() - timedelta(seconds=30)
    db.commit()
    assert client.get("/api/devices").json()[0]["is_online"] is True

    device.last_seen = utc_now() - timedelta(seconds=120)
    db.commit()
    assert client.get("/api/devices").json()[0]["is_online"] is False


def test_assign_and_unassign_room(client, db):
    device = make_device(db)
    room = make_room(db)

    assigned = client.put(f"/api/devices/{device.id}/room", json={"room_id": room.id})

    assert assigned.status_code == 200
    assert assigned.json()["assigned_room_name"] == room.room_name
    assert client.get(f"/api/exam-rooms/{room.id}/devices").json()[0]["device_id"] == DEVICE_ID

    unassigned = client.put(f"/api/devices/{device.id}/room", json={"room_id": None})
    assert unassigned.json()["assigned_room_id"] is None
    assert client.get(f"/api/exam-rooms/{room.id}/devices").json() == []


def test_assign_to_missing_room_returns_404(client, db):
    device = make_device(db)

    assert client.put(f"/api/devices/{device.id}/room", json={"room_id": 999}).status_code == 404


def test_rename_and_delete_device(client, db):
    device = make_device(db)

    assert client.put(f"/api/devices/{device.id}", json={"name": "Tên mới"}).json()["name"] == "Tên mới"
    assert client.put(f"/api/devices/{device.id}", json={"name": "  "}).status_code == 422
    assert client.delete(f"/api/devices/{device.id}").status_code == 204
    assert client.delete(f"/api/devices/{device.id}").status_code == 404


class TestDeviceMonitor:
    @pytest.fixture
    def events(self):
        return []

    @pytest.fixture
    def monitor(self, events):
        return DeviceMonitor(get_session_factory(), events.append)

    def test_reports_online_then_offline_once_each(self, monitor, events, db):
        room = make_room(db)
        device = make_device(db, room)

        monitor.check_once()
        assert events == []

        device.last_seen = utc_now()
        db.commit()
        monitor.check_once()
        monitor.check_once()
        assert [(e["is_online"], e["device_id"], e["room_id"]) for e in events] == [(True, DEVICE_ID, room.id)]

        device.last_seen = utc_now() - timedelta(seconds=91)
        db.commit()
        monitor.check_once()
        assert [e["is_online"] for e in events] == [True, False]

    def test_forgets_deleted_devices(self, monitor, events, db):
        device = make_device(db)
        device.last_seen = utc_now()
        db.commit()
        monitor.check_once()

        db.delete(db.get(Device, device.id))
        db.commit()
        monitor.check_once()

        assert len(events) == 1
