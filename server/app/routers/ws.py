"""WebSocket cho web. Tin đầu tiên client gửi phải là {"token": "<JWT>"}.

Token không nằm trên URL để không lọt vào log của server và proxy.
"""
import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from fastapi.concurrency import run_in_threadpool

from ..database import get_session_factory
from ..models import ExamRoom
from ..security import user_from_token
from ..ws_manager import manager

router = APIRouter(tags=["Thời gian thực"])

AUTH_TIMEOUT_SECONDS = 5
CLOSE_UNAUTHORIZED = 4401
CLOSE_NOT_FOUND = 4404


def _token_is_valid(token: str) -> bool:
    with get_session_factory()() as db:
        return user_from_token(db, token) is not None


def _room_exists(room_id: int) -> bool:
    with get_session_factory()() as db:
        return db.get(ExamRoom, room_id) is not None


async def _authenticate(websocket: WebSocket) -> bool:
    await websocket.accept()
    try:
        message = await asyncio.wait_for(websocket.receive_json(), AUTH_TIMEOUT_SECONDS)
        token = message["token"]
        valid = isinstance(token, str) and await run_in_threadpool(_token_is_valid, token)
    except (TimeoutError, ValueError, KeyError, TypeError):
        valid = False
    except WebSocketDisconnect:
        return False
    if not valid:
        await websocket.close(code=CLOSE_UNAUTHORIZED)
    return valid


async def _wait_until_disconnected(websocket: WebSocket) -> None:
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass


@router.websocket("/ws/dashboard")
async def dashboard_socket(websocket: WebSocket) -> None:
    if not await _authenticate(websocket):
        return
    manager.add_dashboard_client(websocket)
    try:
        await websocket.send_json({"event": "ready"})
        await _wait_until_disconnected(websocket)
    finally:
        manager.remove_dashboard_client(websocket)


@router.websocket("/ws/rooms/{room_id}")
async def room_socket(websocket: WebSocket, room_id: int) -> None:
    if not await _authenticate(websocket):
        return
    if not await run_in_threadpool(_room_exists, room_id):
        await websocket.close(code=CLOSE_NOT_FOUND)
        return
    manager.add_room_client(room_id, websocket)
    try:
        await websocket.send_json({"event": "ready"})
        await _wait_until_disconnected(websocket)
    finally:
        manager.remove_room_client(room_id, websocket)
