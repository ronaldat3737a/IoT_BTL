"""Điểm khởi động server:  python -m uvicorn app.main:app --reload"""
import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .database import get_session_factory
from .device_monitor import DeviceMonitor
from .mqtt_service import MqttService
from .routers import auth, dashboard, devices, health, rooms, scan_logs, student_import, students, ws
from .ws_manager import manager

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s")
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    session_factory = get_session_factory()
    manager.bind_loop(asyncio.get_running_loop())

    mqtt_service = None
    if settings.mqtt_host:
        mqtt_service = MqttService(settings, session_factory, manager.publish)
        mqtt_service.start()
    else:
        log.warning("MQTT_HOST trong: server chay khong co MQTT")
    app.state.mqtt_service = mqtt_service

    monitor_task = asyncio.create_task(DeviceMonitor(session_factory, manager.publish).run())
    yield
    monitor_task.cancel()
    if mqtt_service:
        mqtt_service.stop()
    manager.bind_loop(None)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Điểm danh phòng thi", version="0.1.0", lifespan=lifespan)
    # Web gửi JWT qua header Authorization nên không cần allow_credentials
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    for module in (health, auth, student_import, students, rooms, devices, scan_logs, dashboard, ws):
        app.include_router(module.router)
    return app


app = create_app()
