"""Import Excel/CSV. Mọi số CCCD và họ tên đều là giả."""
import io
import unicodedata

import openpyxl
import pytest
from sqlalchemy import select

from app import import_service
from app.import_service import field_for_header
from app.models import Student, StudentStatus
from app.pii import decrypt_student_cccd

from .factories import make_student

CCCD_A = "001200000123"
CCCD_B = "079200000456"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def xlsx_bytes(rows):
    workbook = openpyxl.Workbook()
    for row in rows:
        workbook.active.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def upload(client, content, filename="ds.xlsx", dry_run=False):
    return client.post(
        "/api/students/import",
        params={"dry_run": str(dry_run).lower()},
        files={"file": (filename, content, XLSX)},
    )


def upload_rows(client, rows, **kwargs):
    return upload(client, xlsx_bytes(rows), **kwargs)


def get_student(db, mssv):
    db.expire_all()
    return db.scalar(select(Student).where(Student.mssv == mssv))


def test_import_routes_require_login(anonymous_client):
    assert anonymous_client.get("/api/students/import-template").status_code == 401
    assert upload(anonymous_client, b"").status_code == 401


def test_import_maps_columns_by_header_name_in_any_order(client, db):
    response = upload_rows(
        client,
        [
            ["Lớp", "CCCD", "Họ và tên", "Card UID", "Khóa", "MSSV", "Khoa", "Email", "Trạng thái"],
            ["IT1", CCCD_A, "Nguyễn Văn An", "0a1b2c3d", "K66", "20210001", "CNTT", "an@example.com", "blocked"],
        ],
    )

    assert response.status_code == 200
    body = response.json()
    assert (body["created"], body["updated"], body["error_rows"]) == (1, 0, 0)
    student = get_student(db, "20210001")
    assert student.full_name == "Nguyễn Văn An"
    assert student.card_uid == "0A1B2C3D"
    assert decrypt_student_cccd(student) == CCCD_A
    assert student.class_name == "IT1"
    assert student.course_year == "K66"
    assert student.faculty == "CNTT"
    assert student.email == "an@example.com"
    assert student.status == StudentStatus.BLOCKED


@pytest.mark.parametrize(
    "header, expected",
    [
        ("MSSV", "mssv"),
        ("mã sinh viên", "mssv"),
        ("Họ tên", "full_name"),
        ("HỌ VÀ TÊN", "full_name"),
        ("Card ID", "card_uid"),
        ("card_uid", "card_uid"),
        ("Căn cước công dân", "cccd"),
        ("Số CCCD", "cccd"),
        ("Khoa", "faculty"),
        ("Khóa", "course_year"),
        ("Khoá", "course_year"),
        ("Khóa học", "course_year"),
        ("Trường/Viện", "faculty"),
        ("Lớp", "class_name"),
        ("Trạng thái", "status"),
        ("Ghi chú", None),
        ("", None),
    ],
)
def test_header_names(header, expected):
    assert field_for_header(header) == expected


def test_reports_ignored_columns(client):
    body = upload_rows(client, [["MSSV", "Họ tên", "Ghi chú"], ["20210001", "An", "x"]]).json()

    assert body["ignored_columns"] == ["Ghi chú"]
    assert body["columns"] == {"mssv": "MSSV", "full_name": "Họ tên"}


def test_finds_header_below_title_rows_and_reports_real_row_numbers(client):
    response = upload_rows(
        client,
        [
            ["DANH SÁCH SINH VIÊN"],
            [],
            ["MSSV", "Họ tên"],
            ["20210001", "An"],
            ["sai", "Bình"],
        ],
    )

    body = response.json()
    assert body["created"] == 1
    assert body["issues"][0]["row"] == 5


@pytest.mark.parametrize(
    "rows",
    [
        [["MSSV", "Lớp"], ["20210001", "IT1"]],
        [["Họ tên", "Lớp"], ["An", "IT1"]],
        [["A", "B"], ["1", "2"]],
        [],
    ],
)
def test_rejects_file_missing_required_columns(client, rows):
    response = upload_rows(client, rows)

    assert response.status_code == 400
    assert "MSSV và Họ tên" in response.json()["detail"]


def test_rejects_two_columns_with_same_meaning(client):
    response = upload_rows(client, [["MSSV", "Họ tên", "Họ và tên"], ["20210001", "An", "An"]])

    assert response.status_code == 400
    assert "Họ tên" in response.json()["detail"]


def test_dry_run_reports_same_counts_but_saves_nothing(client, db):
    rows = [["MSSV", "Họ tên", "CCCD"], ["20210001", "An", CCCD_A], ["sai", "Bình", ""]]

    preview = upload_rows(client, rows, dry_run=True).json()

    assert preview["dry_run"] is True
    assert (preview["created"], preview["error_rows"]) == (1, 1)
    assert db.scalars(select(Student)).all() == []

    saved = upload_rows(client, rows, dry_run=False).json()
    assert (saved["created"], saved["error_rows"]) == (1, 1)
    assert get_student(db, "20210001") is not None


def test_dry_run_is_the_default(client, db):
    response = client.post(
        "/api/students/import",
        files={"file": ("ds.xlsx", xlsx_bytes([["MSSV", "Họ tên"], ["20210001", "An"]]), XLSX)},
    )

    assert response.json()["dry_run"] is True
    assert db.scalars(select(Student)).all() == []


def test_existing_mssv_is_updated_and_blank_cells_keep_data(client, db):
    make_student(db, mssv="20210001", full_name="Tên Cũ", card_uid="AAAA1111", cccd=CCCD_A)

    body = upload_rows(
        client,
        [["MSSV", "Họ tên", "Card UID", "CCCD", "Lớp"], ["20210001", "", "", "", "IT9"]],
    ).json()

    assert (body["created"], body["updated"], body["error_rows"]) == (0, 1, 0)
    student = get_student(db, "20210001")
    assert student.full_name == "Tên Cũ"
    assert student.card_uid == "AAAA1111"
    assert decrypt_student_cccd(student) == CCCD_A
    assert student.class_name == "IT9"


def test_bad_rows_do_not_stop_good_rows(client, db):
    body = upload_rows(
        client,
        [
            ["MSSV", "Họ tên", "CCCD", "Email"],
            ["20210001", "Đúng Một", "", ""],
            ["123", "MSSV ngắn", "", ""],
            ["20210003", "", "", ""],
            ["20210004", "CCCD sai", "123", ""],
            ["20210005", "Email sai", "", "khong-phai-email"],
            ["20210006", "Đúng Hai", "", ""],
        ],
    ).json()

    assert (body["created"], body["error_rows"]) == (2, 4)
    assert {student.mssv for student in db.scalars(select(Student))} == {"20210001", "20210006"}
    messages = {issue["row"]: " ".join(issue["errors"]) for issue in body["issues"]}
    assert "6 đến 10 chữ số" in messages[3]
    assert "Họ tên" in messages[4]
    assert "12 chữ số" in messages[5]
    assert "Email" in messages[6]


def test_duplicates_inside_file_are_reported(client, db):
    body = upload_rows(
        client,
        [
            ["MSSV", "Họ tên", "Card UID", "CCCD"],
            ["20210001", "An", "AAAA1111", CCCD_A],
            ["20210001", "Lặp MSSV", "", ""],
            ["20210002", "Lặp thẻ", "AAAA1111", ""],
            ["20210003", "Lặp CCCD", "", CCCD_A],
        ],
    ).json()

    assert (body["created"], body["error_rows"]) == (1, 3)
    messages = [" ".join(issue["errors"]) for issue in body["issues"]]
    assert "MSSV lặp lại với dòng 2" in messages[0]
    assert "Card UID trùng với dòng 2" in messages[1]
    assert "CCCD trùng với dòng 2" in messages[2]


def test_identifiers_owned_by_another_student_are_reported(client, db):
    make_student(db, mssv="20210001", card_uid="AAAA1111", cccd=CCCD_A)

    body = upload_rows(
        client,
        [
            ["MSSV", "Họ tên", "Card UID", "CCCD"],
            ["20210002", "Trùng thẻ", "AAAA1111", ""],
            ["20210003", "Trùng CCCD", "", CCCD_A],
        ],
    ).json()

    assert body["error_rows"] == 2
    assert all("MSSV 20210001" in issue["errors"][0] for issue in body["issues"])
    assert CCCD_A not in repr(body)


def test_student_can_reimport_own_identifiers(client, db):
    make_student(db, mssv="20210001", card_uid="AAAA1111", cccd=CCCD_A)

    body = upload_rows(
        client, [["MSSV", "Họ tên", "Card UID", "CCCD"], ["20210001", "An", "AAAA1111", CCCD_A]]
    ).json()

    assert (body["updated"], body["error_rows"]) == (1, 0)


@pytest.mark.parametrize(
    "cell, expected",
    [(1200000123, "001200000123"), (79200000456, "079200000456"), (79200000456.0, "079200000456")],
)
def test_numeric_excel_cell_gets_leading_zeros_back_with_warning(client, db, cell, expected):
    body = upload_rows(client, [["MSSV", "Họ tên", "CCCD"], ["20210001", "An", cell]]).json()

    assert (body["created"], body["warning_rows"]) == (1, 1)
    assert decrypt_student_cccd(get_student(db, "20210001")) == expected
    warning = body["issues"][0]["warnings"][0]
    assert "số 0" in warning
    assert expected not in warning


def test_text_cell_is_not_padded(client):
    body = upload_rows(client, [["MSSV", "Họ tên", "CCCD"], ["20210001", "An", "79200000456"]]).json()

    assert body["error_rows"] == 1
    assert "12 chữ số" in body["issues"][0]["errors"][0]


def test_numeric_mssv_cell_is_accepted(client, db):
    upload_rows(client, [["MSSV", "Họ tên"], [20210001, "An"]])

    assert get_student(db, "20210001") is not None


@pytest.mark.parametrize("cell", [123456789, 12345])
def test_numeric_cell_too_short_is_not_padded(client, cell):
    body = upload_rows(client, [["MSSV", "Họ tên", "CCCD"], ["20210001", "An", cell]]).json()

    assert body["error_rows"] == 1
    assert "12 chữ số" in body["issues"][0]["errors"][0]


def test_csv_with_bom_semicolon_and_lost_zero(client, db):
    content = "﻿Họ tên;MSSV;CCCD\nNguyễn Văn An;20210001;79200000456\n".encode("utf-8")

    body = upload(client, content, filename="ds.csv").json()

    assert (body["created"], body["warning_rows"]) == (1, 1)
    student = get_student(db, "20210001")
    assert student.full_name == "Nguyễn Văn An"
    assert decrypt_student_cccd(student) == "079200000456"


def test_csv_with_windows_vietnamese_encoding(client, db):
    # cp1258 lưu dấu thanh thành ký tự riêng: "ớ" là "ơ" + dấu sắc, "ọ" là "o" + dấu nặng
    lop = "Lớp"
    ho_ten = "Họ tên"
    ten_sinh_vien = "Tràn Thị"
    content = f"MSSV,{lop},{ho_ten}\n20210001,IT1,{ten_sinh_vien}\n".encode("cp1258")

    body = upload(client, content, filename="ds.csv").json()

    assert body["created"] == 1
    student = get_student(db, "20210001")
    assert student.class_name == "IT1"
    assert student.full_name == unicodedata.normalize("NFC", ten_sinh_vien)


def test_csv_scientific_notation_is_explained(client):
    content = "MSSV,Họ tên,CCCD\n20210001,An,7.92E+10\n".encode("utf-8")

    body = upload(client, content, filename="ds.csv").json()

    assert body["error_rows"] == 1
    assert "dạng số khoa học" in body["issues"][0]["errors"][0]


def test_full_cccd_never_appears_in_response(client):
    response = upload_rows(
        client,
        [["MSSV", "Họ tên", "CCCD"], ["20210001", "An", CCCD_A], ["20210002", "Bình", CCCD_A]],
        dry_run=True,
    )

    assert CCCD_A not in response.text
    assert response.json()["preview"][0]["cccd_masked"] == "********0123"


def test_status_values(client, db):
    body = upload_rows(
        client,
        [
            ["MSSV", "Họ tên", "Trạng thái"],
            ["20210001", "An", "Bị chặn"],
            ["20210002", "Bình", "Hoạt động"],
            ["20210003", "Cường", "lạ"],
        ],
    ).json()

    assert get_student(db, "20210001").status == StudentStatus.BLOCKED
    assert get_student(db, "20210002").status == StudentStatus.ACTIVE
    assert "Trạng thái" in body["issues"][0]["errors"][0]


def test_blank_rows_are_skipped(client):
    body = upload_rows(client, [["MSSV", "Họ tên"], ["20210001", "An"], [None, None], ["20210002", "Bình"]]).json()

    assert (body["total_rows"], body["created"]) == (2, 2)


def test_short_rows_do_not_crash(client):
    body = upload(client, "MSSV,Họ tên,Lớp\n20210001,An\n20210002\n".encode(), filename="ds.csv").json()

    assert (body["created"], body["error_rows"]) == (1, 1)


@pytest.mark.parametrize(
    "filename, content, message",
    [
        ("ds.xlsx", b"khong phai excel", "Không đọc được file Excel"),
        ("ds.xls", b"x", "Không hỗ trợ file .xls"),
        ("ds.pdf", b"x", "Chỉ nhận file"),
        ("", b"x", "Chỉ nhận file"),
    ],
)
def test_rejects_unreadable_files(client, filename, content, message):
    response = upload(client, content, filename=filename or "khong-co-duoi")

    assert response.status_code == 400
    assert message in response.json()["detail"]


def test_rejects_file_too_large(client, monkeypatch):
    monkeypatch.setattr(import_service, "MAX_FILE_BYTES", 10)

    response = upload(client, b"x" * 11, filename="ds.csv")

    assert response.status_code == 400
    assert "lớn quá" in response.json()["detail"]


def test_rejects_too_many_rows(client, monkeypatch):
    monkeypatch.setattr(import_service, "MAX_ROWS", 2)
    content = "MSSV,Họ tên\n" + "".join(f"2021000{i},Tên\n" for i in range(5))

    response = upload(client, content.encode(), filename="ds.csv")

    assert response.status_code == 400
    assert "quá 2 dòng" in response.json()["detail"]


def test_template_can_be_imported_back(client, db):
    response = client.get("/api/students/import-template")

    assert response.status_code == 200
    assert response.headers["content-type"] == XLSX

    workbook = openpyxl.load_workbook(io.BytesIO(response.content))
    sheet = workbook.active
    headers = [cell.value for cell in sheet[1]]
    assert headers == ["MSSV", "Họ tên", "Card UID", "CCCD", "Email", "Khoa", "Lớp", "Khóa", "Trạng thái"]
    assert sheet["D2"].number_format == "@"
    assert sheet["A2"].number_format == "@"

    sheet["A2"] = "20210001"
    sheet["B2"] = "An"
    sheet["D2"] = CCCD_A
    buffer = io.BytesIO()
    workbook.save(buffer)
    body = upload(client, buffer.getvalue()).json()

    assert (body["created"], body["error_rows"]) == (1, 0)
    assert decrypt_student_cccd(get_student(db, "20210001")) == CCCD_A


def test_import_template_route_is_not_treated_as_mssv(client):
    assert client.get("/api/students/import-template").headers["content-type"] == XLSX
