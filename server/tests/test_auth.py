from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app import cli
from app.config import get_settings
from app.security import create_access_token

from .conftest import TEST_EMAIL, TEST_PASSWORD


def test_login_returns_token_that_opens_me(anonymous_client, teacher):
    response = anonymous_client.post(
        "/api/auth/login", json={"email": TEST_EMAIL.upper(), "password": TEST_PASSWORD}
    )

    assert response.status_code == 200
    token = response.json()["access_token"]
    assert "password_hash" not in response.text

    me = anonymous_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == TEST_EMAIL


@pytest.mark.parametrize(
    "email, password",
    [(TEST_EMAIL, "sai-mat-khau"), ("khong-ton-tai@example.com", TEST_PASSWORD), (TEST_EMAIL, "x" * 100)],
)
def test_login_rejects_bad_credentials_with_same_message(anonymous_client, teacher, email, password):
    response = anonymous_client.post("/api/auth/login", json={"email": email, "password": password})

    assert response.status_code == 401
    assert response.json()["detail"] == "Email hoặc mật khẩu không đúng"


def test_there_is_no_public_registration(anonymous_client):
    response = anonymous_client.post(
        "/api/auth/register", json={"email": "a@example.com", "password": "12345678"}
    )

    assert response.status_code in (404, 405)


@pytest.mark.parametrize(
    "header",
    [
        None,
        "Bearer not-a-token",
        "Bearer "
        + jwt.encode({"sub": "1", "exp": datetime.now(timezone.utc) + timedelta(hours=1)}, "k" * 32),
    ],
)
def test_me_rejects_missing_or_forged_token(anonymous_client, teacher, header):
    headers = {"Authorization": header} if header else {}

    assert anonymous_client.get("/api/auth/me", headers=headers).status_code == 401


def test_me_rejects_expired_token(anonymous_client, teacher):
    token = jwt.encode(
        {"sub": str(teacher.id), "exp": datetime.now(timezone.utc) - timedelta(seconds=1)},
        get_settings().jwt_secret_key,
        algorithm="HS256",
    )

    response = anonymous_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_token_of_deleted_user_is_rejected(anonymous_client, db, teacher):
    token = create_access_token(teacher.id)
    db.delete(teacher)
    db.commit()

    response = anonymous_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_cli_create_user_rejects_duplicates_and_bad_input(db, teacher):
    with pytest.raises(cli.CliError, match="đã có tài khoản"):
        cli.create_user(db, TEST_EMAIL, "Trùng", "mat-khau-moi-123")
    with pytest.raises(cli.CliError, match="ít nhất"):
        cli.create_user(db, "moi@example.com", "Mới", "ngan")
    with pytest.raises(cli.CliError, match="Email không hợp lệ"):
        cli.create_user(db, "khong-phai-email", "Mới", "mat-khau-moi-123")


def test_cli_reset_password_changes_login(anonymous_client, db, teacher):
    cli.reset_password(db, TEST_EMAIL, "mat-khau-moi-456")

    old = anonymous_client.post("/api/auth/login", json={"email": TEST_EMAIL, "password": TEST_PASSWORD})
    new = anonymous_client.post("/api/auth/login", json={"email": TEST_EMAIL, "password": "mat-khau-moi-456"})
    assert old.status_code == 401
    assert new.status_code == 200
