"""Mọi số CCCD trong test đều là số giả."""
import logging
import unicodedata

import pytest
from cryptography.fernet import Fernet

from app import pii
from app.models import Student

FAKE_CCCD = "001200000123"
OTHER_FAKE_CCCD = "079200000456"


def make_student(client, **overrides):
    body = {"mssv": "20210001", "full_name": "Nguyễn Văn An", **overrides}
    return client.post("/api/students", json=body)


def test_all_student_routes_require_login(anonymous_client):
    assert anonymous_client.get("/api/students").status_code == 401
    assert anonymous_client.post("/api/students", json={}).status_code == 401
    assert anonymous_client.get("/api/students/20210001").status_code == 401
    assert anonymous_client.get("/api/students/20210001/cccd").status_code == 401
    assert anonymous_client.put("/api/students/20210001", json={}).status_code == 401
    assert anonymous_client.delete("/api/students/20210001").status_code == 401


def test_create_masks_cccd_everywhere_except_reveal(client):
    created = make_student(client, cccd=FAKE_CCCD)

    assert created.status_code == 201
    assert created.json()["cccd_masked"] == "********0123"
    assert FAKE_CCCD not in created.text

    listing = client.get("/api/students")
    detail = client.get("/api/students/20210001")
    assert FAKE_CCCD not in listing.text
    assert FAKE_CCCD not in detail.text
    assert listing.json()["items"][0]["cccd_masked"] == "********0123"
    assert detail.json()["cccd_masked"] == "********0123"

    revealed = client.get("/api/students/20210001/cccd")
    assert revealed.status_code == 200
    assert revealed.json() == {"cccd": FAKE_CCCD}


def test_cccd_is_not_stored_in_plain_text(client, db):
    make_student(client, cccd=FAKE_CCCD)

    student = db.query(Student).one()
    assert FAKE_CCCD not in student.cccd_encrypted
    assert FAKE_CCCD not in student.cccd_hash
    assert student.cccd_last4 == "0123"
    assert pii.decrypt_student_cccd(student) == FAKE_CCCD


def test_reveal_is_logged_without_the_number(client, caplog):
    make_student(client, cccd=FAKE_CCCD)

    with caplog.at_level(logging.INFO, logger="app.routers.students"):
        client.get("/api/students/20210001/cccd")

    assert "20210001" in caplog.text
    assert FAKE_CCCD not in caplog.text


def test_reveal_without_cccd_returns_404(client):
    make_student(client)

    assert client.get("/api/students/20210001/cccd").status_code == 404


def test_reveal_with_wrong_key_fails_clearly(client, db, monkeypatch):
    make_student(client, cccd=FAKE_CCCD)
    monkeypatch.setattr(pii, "_fernet", lambda: Fernet(Fernet.generate_key()))

    response = client.get("/api/students/20210001/cccd")

    assert response.status_code == 500
    assert "CCCD_FERNET_KEY" in response.json()["detail"]


@pytest.mark.parametrize("bad_cccd", ["12345678901", "1234567890123", "12345678901a", "001 200 000 12"])
def test_rejects_cccd_that_is_not_12_digits(client, bad_cccd):
    response = make_student(client, cccd=bad_cccd)

    assert response.status_code == 422
    assert "12 chữ số" in response.text


@pytest.mark.parametrize("bad_mssv", ["12345", "12345678901", "2021000a", ""])
def test_rejects_invalid_mssv(client, bad_mssv):
    assert make_student(client, mssv=bad_mssv).status_code == 422


def test_rejects_blank_name_and_bad_email(client):
    assert make_student(client, full_name="   ").status_code == 422
    assert make_student(client, email="khong-phai-email").status_code == 422


def test_form_with_blank_optional_fields_is_accepted(client):
    """Form trên web gửi chuỗi rỗng cho các ô không nhập."""
    blank = {"card_uid": "", "email": "", "faculty": "", "class_name": "", "course_year": ""}

    created = make_student(client, cccd="", **blank)
    updated = client.put("/api/students/20210001", json={"full_name": "Tên Mới", "status": "ACTIVE", **blank})

    assert created.status_code == 201
    assert created.json()["class_name"] is None
    assert updated.status_code == 200
    assert updated.json()["faculty"] is None


@pytest.mark.parametrize(
    "field, length", [("faculty", 256), ("class_name", 101), ("course_year", 21), ("full_name", 256)]
)
def test_rejects_text_that_is_too_long(client, field, length):
    assert make_student(client, **{field: "x" * length}).status_code == 422


def test_normalizes_card_uid_and_vietnamese_name(client):
    decomposed = unicodedata.normalize("NFD", "Nguyễn  Văn An")

    response = make_student(client, card_uid="0a 1b 2c 3d", full_name=decomposed)

    assert response.json()["card_uid"] == "0A1B2C3D"
    assert response.json()["full_name"] == unicodedata.normalize("NFC", "Nguyễn Văn An")


@pytest.mark.parametrize(
    "field, value, expected",
    [("card_uid", "0A1B2C3D", "Card UID"), ("cccd", FAKE_CCCD, "CCCD")],
)
def test_rejects_identifier_already_used_by_another_student(client, field, value, expected):
    make_student(client, **{field: value})

    response = make_student(client, mssv="20210002", **{field: value})

    assert response.status_code == 409
    assert expected in response.json()["detail"]
    assert "20210001" in response.json()["detail"]
    assert FAKE_CCCD not in response.text


def test_rejects_duplicate_mssv(client):
    make_student(client)

    assert make_student(client).status_code == 409


def test_one_student_can_have_card_and_cccd_and_update_keeps_own_values(client):
    make_student(client, card_uid="0A1B2C3D", cccd=FAKE_CCCD)

    response = client.put(
        "/api/students/20210001",
        json={"card_uid": "0A1B2C3D", "cccd": FAKE_CCCD, "class_name": "IT1"},
    )

    assert response.status_code == 200
    assert response.json()["class_name"] == "IT1"
    assert response.json()["card_uid"] == "0A1B2C3D"


def test_update_rejects_identifier_of_another_student(client):
    make_student(client, cccd=FAKE_CCCD)
    make_student(client, mssv="20210002", cccd=OTHER_FAKE_CCCD)

    response = client.put("/api/students/20210002", json={"cccd": FAKE_CCCD})

    assert response.status_code == 409
    assert client.get("/api/students/20210002/cccd").json()["cccd"] == OTHER_FAKE_CCCD


def test_update_changes_only_sent_fields_and_blank_clears(client):
    make_student(client, card_uid="0A1B2C3D", cccd=FAKE_CCCD, email="an@example.com")

    client.put("/api/students/20210001", json={"class_name": "IT1"})
    kept = client.get("/api/students/20210001").json()
    assert kept["cccd_masked"] == "********0123"
    assert kept["email"] == "an@example.com"

    cleared = client.put("/api/students/20210001", json={"cccd": "", "card_uid": ""}).json()
    assert cleared["cccd_masked"] is None
    assert cleared["card_uid"] is None
    assert client.get("/api/students/20210001/cccd").status_code == 404


def test_update_cannot_blank_required_fields(client):
    make_student(client)

    response = client.put("/api/students/20210001", json={"status": None})

    assert response.status_code == 200
    assert response.json()["status"] == "ACTIVE"
    assert client.put("/api/students/20210001", json={"full_name": "  "}).status_code == 422


def test_search_filter_and_pagination(client):
    make_student(client, mssv="20210001", full_name="Nguyễn Văn An", class_name="IT1", cccd=FAKE_CCCD)
    make_student(client, mssv="20210002", full_name="Trần Thị Bình", class_name="IT2", card_uid="ABCD1234")
    make_student(client, mssv="20210003", full_name="Lê Hoàng Cường", status="BLOCKED")

    def mssvs(**params):
        return [s["mssv"] for s in client.get("/api/students", params=params).json()["items"]]

    assert mssvs(search="trần") == ["20210002"]
    assert mssvs(search="IT1") == ["20210001"]
    assert mssvs(search="abcd12") == ["20210002"]
    assert mssvs(search="20210003") == ["20210003"]
    assert mssvs(search=FAKE_CCCD) == ["20210001"]
    # CCCD chỉ tra được khi nhập đủ số
    assert mssvs(search=FAKE_CCCD[:6]) == []
    assert mssvs(status="BLOCKED") == ["20210003"]

    page = client.get("/api/students", params={"page": 2, "page_size": 2}).json()
    assert page["total"] == 3
    assert [s["mssv"] for s in page["items"]] == ["20210003"]


def test_delete_student(client):
    make_student(client)

    assert client.delete("/api/students/20210001").status_code == 204
    assert client.get("/api/students/20210001").status_code == 404
    assert client.delete("/api/students/20210001").status_code == 404
