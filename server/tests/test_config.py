"""Server phải từ chối khởi động khi thiếu cấu hình bắt buộc."""
import os
import subprocess
import sys
from pathlib import Path

from cryptography.fernet import Fernet

SERVER_DIR = Path(__file__).resolve().parents[1]
REQUIRED = ("DATABASE_URL", "JWT_SECRET_KEY", "CCCD_FERNET_KEY", "CCCD_HMAC_KEY")


def valid_settings() -> dict[str, str]:
    return {
        "DATABASE_URL": "postgresql://user:db-password-value@127.0.0.1:1/db",
        "JWT_SECRET_KEY": "x" * 32,
        "CCCD_FERNET_KEY": Fernet.generate_key().decode(),
        "CCCD_HMAC_KEY": "y" * 32,
    }


def start_app(tmp_path, **env_vars):
    # Chạy ở thư mục tạm để không đọc phải server/.env của máy đang dùng
    env = {k: v for k, v in os.environ.items() if k not in REQUIRED}
    env.update(env_vars, PYTHONPATH=str(SERVER_DIR))
    return subprocess.run(
        [sys.executable, "-c", "import app.main"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
    )


def test_refuses_to_start_without_required_settings(tmp_path):
    result = start_app(tmp_path)

    assert result.returncode != 0
    for name in REQUIRED:
        assert name in result.stderr


def test_rejects_short_jwt_secret_without_printing_values(tmp_path):
    result = start_app(tmp_path, **{**valid_settings(), "JWT_SECRET_KEY": "short-secret-value"})

    assert result.returncode != 0
    assert "JWT_SECRET_KEY" in result.stderr
    assert "short-secret-value" not in result.stderr
    assert "db-password-value" not in result.stderr


def test_rejects_invalid_fernet_key_without_printing_it(tmp_path):
    result = start_app(tmp_path, **{**valid_settings(), "CCCD_FERNET_KEY": "not-a-fernet-key-value"})

    assert result.returncode != 0
    assert "CCCD_FERNET_KEY" in result.stderr
    assert "not-a-fernet-key-value" not in result.stderr


def test_starts_with_valid_settings(tmp_path):
    result = start_app(tmp_path, **valid_settings())

    assert result.returncode == 0, result.stderr
