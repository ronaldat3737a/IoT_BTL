"""Lệnh quản trị. Chạy trong thư mục server:

    .\\.venv\\Scripts\\python.exe -m app.cli create-user --email gv@example.com --name "Tên giáo viên"
    .\\.venv\\Scripts\\python.exe -m app.cli reset-password --email gv@example.com
"""
import argparse
import getpass
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import get_session_factory
from .models import User
from .schemas import validate_email
from .security import MAX_PASSWORD_BYTES, MIN_PASSWORD_LENGTH, hash_password


class CliError(Exception):
    pass


def check_password(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise CliError(f"Mật khẩu phải có ít nhất {MIN_PASSWORD_LENGTH} ký tự")
    if len(password.encode()) > MAX_PASSWORD_BYTES:
        raise CliError(f"Mật khẩu không được dài quá {MAX_PASSWORD_BYTES} byte")


def normalize_email(email: str) -> str:
    try:
        normalized = validate_email(email.strip())
    except ValueError as exc:
        raise CliError(str(exc)) from None
    if normalized is None:
        raise CliError("Email không được để trống")
    return normalized


def create_user(db: Session, email: str, full_name: str, password: str) -> User:
    email = normalize_email(email)
    full_name = full_name.strip()
    if not full_name:
        raise CliError("Tên không được để trống")
    check_password(password)
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise CliError(f"Email {email} đã có tài khoản")
    user = User(email=email, full_name=full_name, password_hash=hash_password(password))
    db.add(user)
    db.commit()
    return user


def reset_password(db: Session, email: str, password: str) -> None:
    email = normalize_email(email)
    check_password(password)
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        raise CliError(f"Không tìm thấy tài khoản {email}")
    user.password_hash = hash_password(password)
    db.commit()


def prompt_new_password() -> str:
    password = getpass.getpass("Mật khẩu mới: ")
    if password != getpass.getpass("Nhập lại mật khẩu: "):
        raise CliError("Hai lần nhập mật khẩu không khớp")
    return password


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Lệnh quản trị hệ thống điểm danh")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create-user", help="Tạo tài khoản giáo viên")
    create.add_argument("--email", required=True)
    create.add_argument("--name", required=True)
    reset = commands.add_parser("reset-password", help="Đặt lại mật khẩu")
    reset.add_argument("--email", required=True)
    args = parser.parse_args(argv)

    try:
        with get_session_factory()() as db:
            if args.command == "create-user":
                create_user(db, args.email, args.name, prompt_new_password())
                print(f"Đã tạo tài khoản {args.email.strip().lower()}")
            else:
                reset_password(db, args.email, prompt_new_password())
                print(f"Đã đặt lại mật khẩu cho {args.email.strip().lower()}")
    except CliError as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
