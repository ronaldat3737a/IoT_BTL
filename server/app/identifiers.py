"""Chuẩn hóa và phân loại định danh sinh viên: UID thẻ, MSSV, link thẻ HUST, CCCD."""
import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import unquote_plus

MSSV_PATTERN = r"[0-9]{6,10}"
CCCD_PATTERN = r"[0-9]{12}"
CARD_UID_PATTERN = r"[0-9A-F]{4,32}"

# QR trên CCCD: "SốCCCD|SốCMND|HọTên|NgàySinh|GiớiTính|ĐịaChỉ|NgàyCấp"
_CCCD_QR = re.compile(rf"({CCCD_PATTERN})(?:\|.*)?", re.DOTALL)
_HUST_CARD_PREFIX = "https://ctsv.hust.edu.vn/#/card/"

KIND_UID = "uid"
KIND_MSSV = "mssv"
KIND_CCCD = "cccd"


@dataclass(frozen=True)
class Identifier:
    kind: str
    value: str


def is_valid_mssv(value: str) -> bool:
    return re.fullmatch(MSSV_PATTERN, value) is not None


def is_valid_cccd(value: str) -> bool:
    return re.fullmatch(CCCD_PATTERN, value) is not None


def normalize_card_uid(value: str) -> str:
    return re.sub(r"\s+", "", value).upper()


def is_valid_card_uid(value: str) -> bool:
    return re.fullmatch(CARD_UID_PATTERN, value) is not None


def normalize_name(value: str) -> str:
    """Dựng sẵn dấu tiếng Việt (NFC): font trên OLED không vẽ được dấu tổ hợp."""
    return " ".join(unicodedata.normalize("NFC", value).split())


def parse_qr(raw: str) -> Identifier | None:
    """Nhận diện nội dung QR. Trả về None nếu không thuộc dạng nào.

    Chỉ giữ lại số CCCD hoặc MSSV, không giữ phần còn lại của chuỗi QR.
    """
    text = raw.strip()

    cccd_match = _CCCD_QR.fullmatch(text)
    if cccd_match:
        return Identifier(KIND_CCCD, cccd_match.group(1))

    if text.startswith(_HUST_CARD_PREFIX):
        mssv = unquote_plus(text[len(_HUST_CARD_PREFIX) :].split("/", 1)[0]).strip()
        return Identifier(KIND_MSSV, mssv) if is_valid_mssv(mssv) else None

    return Identifier(KIND_MSSV, text) if is_valid_mssv(text) else None
