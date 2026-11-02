"""Phần nhận và trả tin MQTT, dùng client giả nên không cần broker."""
import json
from types import SimpleNamespace

import pytest

from app import mqtt_service
from app.config import get_settings
from app.database import get_session_factory
from app.models import Device
from app.mqtt_service import MqttService, parse_payload, parse_topic

from .factories import DEVICE_ID, FAKE_CCCD, FAKE_MSSV, add_to_room, make_device, make_room, make_student


class FakeClient:
    def __init__(self):
        self.published = []

    def publish(self, topic, payload, qos=0, retain=False):
        self.published.append(SimpleNamespace(topic=topic, payload=json.loads(payload), qos=qos, retain=retain))


@pytest.fixture
def service():
    events = []
    instance = MqttService(get_settings(), get_session_factory(), events.append)
    instance.events = events
    return instance


def deliver(service, topic, payload, retain=False):
    client = FakeClient()
    body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    service._on_message(client, None, SimpleNamespace(topic=topic, payload=body, retain=retain))
    return client.published


def test_reply_goes_to_cmd_topic_of_the_same_device(service, db):
    room = make_room(db)
    make_device(db, room)
    add_to_room(db, room, make_student(db))

    published = deliver(service, f"monitor_student/{DEVICE_ID}/qr", {"qr_data": FAKE_MSSV, "req_id": 9})

    assert len(published) == 1
    message = published[0]
    assert message.topic == f"monitor_student/{DEVICE_ID}/cmd"
    assert message.payload["status"] == "accepted"
    assert message.payload["req_id"] == 9
    assert message.qos == 1
    assert message.retain is False
    assert [event["event"] for event in service.events] == ["scan", "student_checked_in"]


def test_unregistered_device_gets_an_answer(service):
    published = deliver(service, "monitor_student/toolhub_kiosk_x/rfid", {"uid": "ABCD1234"})

    assert published[0].payload == {
        "action": "verify_result",
        "status": "denied",
        "message": "Device not assigned",
    }


@pytest.mark.parametrize("payload", [b"khong phai json", b"\xff\xfe", b"[1,2]", b'{"qr_data":"' + b"x" * 3000 + b'"}'])
def test_broken_payload_still_gets_an_answer(service, db, payload):
    make_device(db, make_room(db))

    published = deliver(service, f"monitor_student/{DEVICE_ID}/qr", payload)

    assert published[0].payload["message"] == "Not found"


def test_server_error_still_gets_an_answer_without_leaking(service, monkeypatch, caplog):
    def explode(*args):
        raise RuntimeError(f"loi co chua {FAKE_CCCD}")

    monkeypatch.setattr(mqtt_service, "handle_scan", explode)

    published = deliver(service, f"monitor_student/{DEVICE_ID}/cccd", {"cccd": FAKE_CCCD, "req_id": 5})

    assert published[0].payload == {
        "action": "verify_result",
        "status": "denied",
        "message": "Server error",
        "req_id": 5,
    }
    assert FAKE_CCCD not in caplog.text


def test_heartbeat_updates_device_and_gets_no_reply(service, db):
    make_device(db)

    published = deliver(service, f"monitor_student/{DEVICE_ID}/heartbeat", {"fw": "3.0"})

    assert published == []
    device = db.query(Device).one()
    db.refresh(device)
    assert device.fw_version == "3.0"
    assert device.last_seen is not None


def test_retained_message_is_ignored(service, db):
    room = make_room(db)
    make_device(db, room)
    add_to_room(db, room, make_student(db))

    assert deliver(service, f"monitor_student/{DEVICE_ID}/qr", {"qr_data": FAKE_MSSV}, retain=True) == []


def test_device_prefix_filter_ignores_other_peoples_devices(service, monkeypatch):
    monkeypatch.setattr(service, "_device_id_prefix", "toolhub_kiosk")

    assert deliver(service, "monitor_student/nguoi_khac/rfid", {"uid": "ABCD1234"}) == []
    assert len(deliver(service, "monitor_student/toolhub_kiosk01/rfid", {"uid": "ABCD1234"})) == 1


def test_own_reply_topic_is_not_processed(service):
    assert deliver(service, f"monitor_student/{DEVICE_ID}/cmd", {"action": "verify_result"}) == []


@pytest.mark.parametrize(
    "topic, expected",
    [
        ("monitor_student/kiosk_01/rfid", ("kiosk_01", "rfid")),
        ("monitor_student/kiosk-01/heartbeat", ("kiosk-01", "heartbeat")),
        ("monitor_student/" + "x" * 37 + "/qr", ("x" * 37, "qr")),
        ("monitor_student/" + "x" * 38 + "/qr", None),
        ("monitor_student/kiosk 01/qr", None),
        ("monitor_student//qr", None),
        ("other/kiosk/qr", None),
        ("monitor_student/kiosk", None),
        ("monitor_student/kiosk/qr/extra", None),
    ],
)
def test_parse_topic(topic, expected):
    assert parse_topic(topic) == expected


def test_parse_payload_rejects_non_objects():
    assert parse_payload(b'{"uid":"AB"}') == {"uid": "AB"}
    assert parse_payload(b"123") is None
    assert parse_payload(b"") is None
