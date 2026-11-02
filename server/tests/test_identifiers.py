"""Mọi số CCCD, địa chỉ, họ tên trong test đều là giả."""
import unicodedata

import pytest

from app.identifiers import KIND_CCCD, KIND_MSSV, Identifier, normalize_name, parse_qr

CCCD_QR = "001200000123|123456789|Nguyễn Văn An|01012000|Nam|Số 1 Đường Giả, Hà Nội|01012021"


@pytest.mark.parametrize(
    "raw, expected",
    [
        (CCCD_QR, Identifier(KIND_CCCD, "001200000123")),
        ("001200000123", Identifier(KIND_CCCD, "001200000123")),
        ("001200000123|", Identifier(KIND_CCCD, "001200000123")),
        (f"  {CCCD_QR}\r\n", Identifier(KIND_CCCD, "001200000123")),
        ("https://ctsv.hust.edu.vn/#/card/20210001/Nguyen_Van_An", Identifier(KIND_MSSV, "20210001")),
        ("https://ctsv.hust.edu.vn/#/card/20210001", Identifier(KIND_MSSV, "20210001")),
        ("123456", Identifier(KIND_MSSV, "123456")),
        ("1234567890", Identifier(KIND_MSSV, "1234567890")),
    ],
)
def test_parse_qr_recognizes_valid_forms(raw, expected):
    assert parse_qr(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "12345",
        "12345678901",
        "1234567890123",
        "00120000012|abc",
        "0012000001234|abc",
        "abc001200000123",
        "https://example.com/#/card/20210001/Ten",
        "http://ctsv.hust.edu.vn/#/card/20210001/Ten",
        "https://ctsv.hust.edu.vn/#/card/abc/Ten",
        "https://ctsv.hust.edu.vn/#/card//Ten",
        "٠١٢٣٤٥٦٧",
    ],
)
def test_parse_qr_rejects_other_forms(raw):
    assert parse_qr(raw) is None


def test_parse_qr_keeps_only_the_number():
    identifier = parse_qr(CCCD_QR)

    assert "Đường" not in repr(identifier)
    assert "01012000" not in repr(identifier)


def test_normalize_name_composes_vietnamese_and_collapses_spaces():
    decomposed = unicodedata.normalize("NFD", "  Nguyễn   Văn An ")

    assert normalize_name(decomposed) == unicodedata.normalize("NFC", "Nguyễn Văn An")
