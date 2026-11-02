"""Kết nối PostgreSQL qua SQLAlchemy."""
import logging
from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from .config import get_settings

log = logging.getLogger(__name__)


@lru_cache
def get_engine() -> Engine:
    return create_engine(
        get_settings().database_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 3},
    )


def database_is_reachable() -> bool:
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError as exc:
        # Chỉ ghi loại lỗi: nội dung lỗi có thể chứa chuỗi kết nối
        log.warning("Khong ket noi duoc database: %s", type(exc).__name__)
        return False
