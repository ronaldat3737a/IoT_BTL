"""Bảo vệ số CCCD: mã hóa để lưu, HMAC để tra cứu, che khi hiển thị."""
import hashlib
import hmac
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from .config import get_settings
from .models import Student


class CccdDecryptError(Exception):
    """Không giải mã được CCCD, thường do CCCD_FERNET_KEY đã bị đổi hoặc mất."""


@lru_cache
def _fernet() -> Fernet:
    return Fernet(get_settings().cccd_fernet_key)


def cccd_lookup_hash(cccd: str) -> str:
    key = get_settings().cccd_hmac_key.encode()
    return hmac.new(key, cccd.encode(), hashlib.sha256).hexdigest()


def mask_cccd(cccd: str) -> str:
    return mask_last4(cccd[-4:])


def mask_last4(last4: str | None) -> str | None:
    return f"********{last4}" if last4 else None


def set_student_cccd(student: Student, cccd: str | None) -> None:
    if cccd is None:
        student.cccd_encrypted = student.cccd_hash = student.cccd_last4 = None
        return
    student.cccd_encrypted = _fernet().encrypt(cccd.encode()).decode()
    student.cccd_hash = cccd_lookup_hash(cccd)
    student.cccd_last4 = cccd[-4:]


def decrypt_student_cccd(student: Student) -> str | None:
    if student.cccd_encrypted is None:
        return None
    try:
        return _fernet().decrypt(student.cccd_encrypted.encode()).decode()
    except InvalidToken as exc:
        raise CccdDecryptError from exc
