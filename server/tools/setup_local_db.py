"""Tạo user và database PostgreSQL cho máy phát triển, rồi sinh file server/.env.

Chạy trong thư mục server:
    .\\.venv\\Scripts\\python.exe tools\\setup_local_db.py

Mật khẩu quản trị chỉ được dùng để kết nối, không được lưu lại. Mật khẩu của user
ứng dụng, JWT secret và khóa CCCD được sinh ngẫu nhiên, chỉ ghi vào .env, không in ra màn hình.
"""
import argparse
import getpass
import re
import secrets
import sys
from pathlib import Path

import psycopg
from cryptography.fernet import Fernet
from psycopg import sql

SERVER_DIR = Path(__file__).resolve().parents[1]
ENV_PATH = SERVER_DIR / ".env"
ENV_EXAMPLE_PATH = SERVER_DIR / ".env.example"


def render_env(example_text: str, values: dict[str, str]) -> str:
    """Điền giá trị vào nội dung .env.example, giữ nguyên các dòng còn lại."""
    for name, value in values.items():
        # Dùng hàm thay thế để ký tự đặc biệt trong giá trị không bị hiểu là cú pháp regex
        example_text = re.sub(rf"^{name}=.*$", lambda _: f"{name}={value}", example_text, flags=re.M)
    return example_text


def ensure_role(connection, role: str, password: str) -> None:
    exists = connection.execute(
        "SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)
    ).fetchone()
    action = "ALTER" if exists else "CREATE"
    connection.execute(
        sql.SQL(action + " ROLE {} WITH LOGIN PASSWORD {}").format(
            sql.Identifier(role), sql.Literal(password)
        )
    )
    print(f"- User {role}: {'đã có, đặt lại mật khẩu' if exists else 'đã tạo'}")


def ensure_database(connection, database: str, role: str) -> None:
    exists = connection.execute(
        "SELECT 1 FROM pg_database WHERE datname = %s", (database,)
    ).fetchone()
    if exists:
        print(f"- Database {database}: đã có, giữ nguyên dữ liệu")
        return
    connection.execute(
        sql.SQL("CREATE DATABASE {} OWNER {} ENCODING 'UTF8' TEMPLATE template0").format(
            sql.Identifier(database), sql.Identifier(role)
        )
    )
    print(f"- Database {database}: đã tạo")


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Tạo database phát triển và file server/.env")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=4567)
    parser.add_argument("--admin-user", default="postgres")
    parser.add_argument("--database", default="exam_attendance")
    parser.add_argument("--role", default="exam_app")
    args = parser.parse_args(argv)

    # Kiểm tra trước để không đổi mật khẩu user khi không ghi được .env tương ứng
    if ENV_PATH.exists():
        print(f"Đã có {ENV_PATH}. Không làm gì để tránh ghi đè. Xóa file này nếu muốn tạo lại.")
        return 1

    admin_password = getpass.getpass(f"Mật khẩu PostgreSQL của user {args.admin_user}: ")
    app_password = secrets.token_urlsafe(24)
    connection_info = {"host": args.host, "port": args.port, "connect_timeout": 5}

    try:
        with psycopg.connect(
            dbname="postgres",
            user=args.admin_user,
            password=admin_password,
            autocommit=True,  # CREATE DATABASE không chạy được trong transaction
            **connection_info,
        ) as admin:
            ensure_role(admin, args.role, app_password)
            ensure_database(admin, args.database, args.role)

        with psycopg.connect(
            dbname=args.database, user=args.role, password=app_password, **connection_info
        ) as app:
            app.execute("SELECT 1")
    except psycopg.OperationalError:
        print(
            "Không kết nối được PostgreSQL. Hãy kiểm tra mật khẩu, cổng và dịch vụ, rồi chạy lại.",
            file=sys.stderr,
        )
        return 1
    print("- Kết nối bằng user mới: thành công")

    database_url = (
        f"postgresql+psycopg://{args.role}:{app_password}"
        f"@{args.host}:{args.port}/{args.database}"
    )
    ENV_PATH.write_text(
        render_env(
            ENV_EXAMPLE_PATH.read_text(encoding="utf-8"),
            {
                "DATABASE_URL": database_url,
                "JWT_SECRET_KEY": secrets.token_urlsafe(48),
                "CCCD_FERNET_KEY": Fernet.generate_key().decode(),
                "CCCD_HMAC_KEY": secrets.token_urlsafe(48),
            },
        ),
        encoding="utf-8",
    )
    print(f"- Đã tạo {ENV_PATH}")
    print("Hoàn tất. Hãy sao lưu CCCD_FERNET_KEY và CCCD_HMAC_KEY ra nơi an toàn.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
