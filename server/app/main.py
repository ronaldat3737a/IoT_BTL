"""Điểm khởi động server:  python -m uvicorn app.main:app --reload"""
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .database import get_session_factory
from .mqtt_service import MqttService
from .routers import auth, health, students

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s")
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    mqtt_service = None
    if settings.mqtt_host:
        mqtt_service = MqttService(settings, get_session_factory())
        mqtt_service.start()
    else:
        log.warning("MQTT_HOST trong: server chay khong co MQTT")
    app.state.mqtt_service = mqtt_service
    yield
    if mqtt_service:
        mqtt_service.stop()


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
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(students.router)
    return app


app = create_app()
