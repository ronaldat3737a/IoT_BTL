"""Theo dõi thiết bị chuyển online/offline để báo cho web.

Offline không có tin nào báo trước (thiết bị chỉ ngừng gửi heartbeat), nên phải kiểm tra định kỳ.
"""
import asyncio
import logging
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from .models import Device
from .scan_service import is_online

log = logging.getLogger(__name__)

CHECK_INTERVAL_SECONDS = 5


class DeviceMonitor:
    def __init__(
        self, session_factory: sessionmaker[Session], publish_event: Callable[[dict], None]
    ) -> None:
        self._session_factory = session_factory
        self._publish_event = publish_event
        self._online: dict[int, bool] = {}

    def check_once(self) -> None:
        with self._session_factory() as db:
            devices = db.scalars(select(Device)).all()

        current: dict[int, bool] = {}
        for device in devices:
            online = is_online(device.last_seen)
            current[device.id] = online
            # Thiết bị mới thấy lần đầu: mặc định coi là offline
            if online != self._online.get(device.id, False):
                self._publish_event(
                    {
                        "event": "device_status",
                        "room_id": device.assigned_room_id,
                        "device_id": device.device_id,
                        "is_online": online,
                        "fw_version": device.fw_version,
                        "last_seen": device.last_seen.isoformat() if device.last_seen else None,
                    }
                )
        self._online = current

    async def run(self) -> None:
        while True:
            try:
                await asyncio.to_thread(self.check_once)
            except Exception as exc:
                log.warning("Loi kiem tra trang thai thiet bi: %s", type(exc).__name__)
            await asyncio.sleep(CHECK_INTERVAL_SECONDS)
