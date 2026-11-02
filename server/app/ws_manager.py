"""Đẩy sự kiện thời gian thực tới web qua WebSocket.

Có hai loại kênh: một kênh cho mỗi phòng thi và một kênh dashboard. Sự kiện có `room_id`
được gửi tới kênh phòng đó và kênh dashboard, sự kiện không có `room_id` chỉ tới dashboard.
"""
import asyncio
import logging

from fastapi import WebSocket

log = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        self._rooms: dict[int, set[WebSocket]] = {}
        self._dashboard: set[WebSocket] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop | None) -> None:
        self._loop = loop

    def add_room_client(self, room_id: int, websocket: WebSocket) -> None:
        self._rooms.setdefault(room_id, set()).add(websocket)

    def remove_room_client(self, room_id: int, websocket: WebSocket) -> None:
        clients = self._rooms.get(room_id)
        if clients is not None:
            clients.discard(websocket)
            if not clients:
                del self._rooms[room_id]

    def add_dashboard_client(self, websocket: WebSocket) -> None:
        self._dashboard.add(websocket)

    def remove_dashboard_client(self, websocket: WebSocket) -> None:
        self._dashboard.discard(websocket)

    def publish(self, event: dict) -> None:
        """Gửi sự kiện. Gọi được từ bất kỳ thread nào (thread MQTT, request API)."""
        if self._loop is not None and not self._loop.is_closed():
            asyncio.run_coroutine_threadsafe(self._broadcast(event), self._loop)

    async def _broadcast(self, event: dict) -> None:
        room_id = event.get("room_id")
        targets = set(self._dashboard)
        if room_id is not None:
            targets |= self._rooms.get(room_id, set())
        for websocket in targets:
            try:
                await websocket.send_json(event)
            except Exception as exc:
                # Client đã rời đi: endpoint của nó sẽ tự dọn khi nhận được lỗi ngắt kết nối
                log.debug("Khong gui duoc su kien WebSocket: %s", type(exc).__name__)


manager = ConnectionManager()
