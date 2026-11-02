"""Server phải từ chối khởi động khi thiếu cấu hình bắt buộc."""
import os
import subprocess
import sys
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parents[1]


def start_app(tmp_path, **env_vars):
    # Chạy ở thư mục tạm để không đọc phải server/.env của máy đang dùng
    env = {k: v for k, v in os.environ.items() if k not in ("DATABASE_URL", "JWT_SECRET_KEY")}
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
    assert "DATABASE_URL" in result.stderr
    assert "JWT_SECRET_KEY" in result.stderr


def test_rejects_short_jwt_secret_without_printing_it(tmp_path):
    result = start_app(
        tmp_path,
        DATABASE_URL="postgresql://user:db-password-value@127.0.0.1:1/db",
        JWT_SECRET_KEY="short-secret-value",
    )

    assert result.returncode != 0
    assert "JWT_SECRET_KEY" in result.stderr
    assert "short-secret-value" not in result.stderr
    assert "db-password-value" not in result.stderr


def test_starts_with_valid_settings(tmp_path):
    result = start_app(
        tmp_path,
        DATABASE_URL="postgresql://user:password@127.0.0.1:1/db",
        JWT_SECRET_KEY="x" * 32,
    )

    assert result.returncode == 0, result.stderr
