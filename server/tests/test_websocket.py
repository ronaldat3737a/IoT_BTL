import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.main import app
from app.scan_service import handle_scan
from app.security import create_access_token
from app.ws_manager import manager

from .factories import DEVICE_ID, FAKE_CCCD, FAKE_MSSV, add_to_room, make_device, make_room, make_student


@pytest.fixture
def live_client():
    # Dùng `with` để chạy lifespan: gắn event loop cho ConnectionManager
    with TestClient(app) as client:
        yield client


def open_socket(socket, token):
    socket.send_json({"token": token})
    assert socket.receive_json() == {"event": "ready"}


@pytest.mark.parametrize("path", ["/ws/dashboard", "/ws/rooms/1"])
def test_socket_rejects_bad_token(live_client, path):
    with live_client.websocket_connect(path) as socket:
        socket.send_json({"token": "khong-hop-le"})
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
    assert closed.value.code == 4401


def test_socket_rejects_message_without_token(live_client):
    with live_client.websocket_connect("/ws/dashboard") as socket:
        socket.send_json({"khac": 1})
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
    assert closed.value.code == 4401


def test_socket_rejects_non_json_first_message(live_client):
    with live_client.websocket_connect("/ws/dashboard") as socket:
        socket.send_text("khong phai json")
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
    assert closed.value.code == 4401


def test_room_socket_rejects_missing_room(live_client, teacher):
    with live_client.websocket_connect("/ws/rooms/999") as socket:
        socket.send_json({"token": create_access_token(teacher.id)})
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
    assert closed.value.code == 4404


def test_room_socket_receives_check_in_without_cccd(live_client, db, teacher):
    room = make_room(db)
    make_device(db, room)
    add_to_room(db, room, make_student(db))

    with live_client.websocket_connect(f"/ws/rooms/{room.id}") as socket:
        open_socket(socket, create_access_token(teacher.id))

        for event in handle_scan(db, DEVICE_ID, "cccd", {"cccd": FAKE_CCCD}).events:
            manager.publish(event)

        scan = socket.receive_json()
        checked_in = socket.receive_json()

    assert scan["event"] == "scan"
    assert scan["scan"]["identifier"] == "********0123"
    assert checked_in["event"] == "student_checked_in"
    assert checked_in["mssv"] == FAKE_MSSV
    assert FAKE_CCCD not in repr(scan) + repr(checked_in)


def test_room_socket_only_gets_events_of_its_room(live_client, db, teacher):
    room = make_room(db)
    other = make_room(db, room_name="Phòng khác")

    with live_client.websocket_connect(f"/ws/rooms/{room.id}") as socket:
        open_socket(socket, create_access_token(teacher.id))

        manager.publish({"event": "room_status", "room_id": other.id, "is_open": False})
        manager.publish({"event": "room_status", "room_id": room.id, "is_open": False})

        assert socket.receive_json()["room_id"] == room.id


def test_dashboard_socket_gets_events_of_every_room(live_client, db, teacher):
    with live_client.websocket_connect("/ws/dashboard") as socket:
        open_socket(socket, create_access_token(teacher.id))

        manager.publish({"event": "room_status", "room_id": 1, "is_open": True})
        manager.publish({"event": "device_status", "room_id": None, "is_online": True})

        assert socket.receive_json()["event"] == "room_status"
        assert socket.receive_json()["event"] == "device_status"


def test_opening_room_through_api_notifies_room_socket(live_client, db, teacher):
    room = make_room(db, is_open=False)
    token = create_access_token(teacher.id)

    with live_client.websocket_connect(f"/ws/rooms/{room.id}") as socket:
        open_socket(socket, token)
        response = live_client.post(
            f"/api/exam-rooms/{room.id}/open", headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == 200
        assert socket.receive_json() == {"event": "room_status", "room_id": room.id, "is_open": True}


def test_disconnected_client_is_removed(live_client, db, teacher):
    room = make_room(db)

    with live_client.websocket_connect(f"/ws/rooms/{room.id}") as socket:
        open_socket(socket, create_access_token(teacher.id))
        assert room.id in manager._rooms

    # Chờ server xử lý xong việc đóng kết nối
    live_client.get("/api/health")
    assert room.id not in manager._rooms
