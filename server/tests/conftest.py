"""Test chạy trên PostgreSQL thật, trong một schema riêng được tạo mới và xóa sau mỗi lần chạy.

Chuỗi kết nối lấy từ biến TEST_DATABASE_URL, hoặc DATABASE_URL trong server/.env.
Dữ liệu thật trong schema public không bị đụng tới. Các khóa bên dưới chỉ dùng cho test.
"""
import atexit
import os
import uuid
from pathlib import Path

import psycopg
import pytest
from cryptography.fernet import Fernet
from dotenv import dotenv_values
from sqlalchemy.engine import make_url

SERVER_DIR = Path(__file__).resolve().parents[1]
TEST_SCHEMA = f"test_{uuid.uuid4().hex[:12]}"

_base_url = os.environ.get("TEST_DATABASE_URL") or dotenv_values(SERVER_DIR / ".env").get("DATABASE_URL")
if not _base_url:
    pytest.exit("Can DATABASE_URL trong server/.env hoac bien TEST_DATABASE_URL de chay test", returncode=2)

_url = make_url(_base_url).set(drivername="postgresql+psycopg")


def _admin_connect():
    return psycopg.connect(
        host=_url.host,
        port=_url.port,
        user=_url.username,
        password=_url.password,
        dbname=_url.database,
        autocommit=True,
    )


with _admin_connect() as _connection:
    _connection.execute(f'CREATE SCHEMA "{TEST_SCHEMA}"')

os.environ["DATABASE_URL"] = _url.update_query_dict(
    {"options": f"-csearch_path={TEST_SCHEMA}"}
).render_as_string(hide_password=False)
os.environ["JWT_SECRET_KEY"] = "test-only-secret-key-with-at-least-32-characters"
os.environ["CCCD_FERNET_KEY"] = Fernet.generate_key().decode()
os.environ["CCCD_HMAC_KEY"] = "test-only-hmac-key-with-at-least-32-characters"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"
os.environ["MQTT_HOST"] = ""
os.environ["MQTT_DEVICE_ID_PREFIX"] = ""


def _drop_test_schema():
    # Dùng atexit: pytest có thể thoát trước khi vào phiên chạy, ví dụ khi sai tham số dòng lệnh
    with _admin_connect() as connection:
        connection.execute(f'DROP SCHEMA IF EXISTS "{TEST_SCHEMA}" CASCADE')


atexit.register(_drop_test_schema)


def pytest_sessionfinish(session, exitstatus):
    from app.database import get_engine

    get_engine().dispose()


def alembic_config():
    from alembic.config import Config

    config = Config(str(SERVER_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(SERVER_DIR / "migrations"))
    return config


@pytest.fixture(scope="session", autouse=True)
def database_schema():
    """Tạo bảng bằng migration thật, nên test cũng kiểm tra luôn migration."""
    from alembic import command

    command.upgrade(alembic_config(), "head")


@pytest.fixture(autouse=True)
def clean_tables(database_schema):
    from sqlalchemy import text

    from app.database import get_engine
    from app.models import Base

    yield
    tables = ", ".join(f'"{table.name}"' for table in Base.metadata.sorted_tables)
    with get_engine().begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


@pytest.fixture
def db():
    from app.database import get_session_factory

    with get_session_factory()() as session:
        yield session


@pytest.fixture
def anonymous_client():
    from fastapi.testclient import TestClient

    from app.main import app

    return TestClient(app)


TEST_EMAIL = "giaovien@example.com"
TEST_PASSWORD = "mat-khau-test-123"


@pytest.fixture
def teacher(db):
    from app.cli import create_user

    return create_user(db, TEST_EMAIL, "Giáo Viên Test", TEST_PASSWORD)


@pytest.fixture
def client(anonymous_client, teacher):
    from app.security import create_access_token

    anonymous_client.headers["Authorization"] = f"Bearer {create_access_token(teacher.id)}"
    return anonymous_client
