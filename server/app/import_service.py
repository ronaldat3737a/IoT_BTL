"""Import danh sách sinh viên từ Excel/CSV. Cột được nhận theo tên tiêu đề, không theo vị trí.

Xem trước và lưu thật dùng chung một đường xử lý, chỉ khác ở bước cuối (rollback hay commit),
nên kết quả xem trước luôn đúng với kết quả khi lưu.
"""
import csv
import io
import re
import unicodedata
import zipfile
from dataclasses import dataclass, field

import openpyxl
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import Student, StudentStatus
from .pii import cccd_lookup_hash, mask_cccd, mask_last4, set_student_cccd
from .schemas import validate_card_uid, validate_cccd, validate_email, validate_full_name, validate_mssv

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_ROWS = 20000
MAX_ISSUE_ROWS = 500
PREVIEW_ROWS = 20
HEADER_SEARCH_ROWS = 10
TEMPLATE_TEXT_ROWS = 1000

_MAX_TEXT_LENGTHS = {"email": 255, "faculty": 255, "class_name": 100, "course_year": 20}

# So khớp sau khi bỏ dấu, chữ hoa và ký tự đặc biệt, nên "Họ và tên" khớp với "hovaten"
_HEADER_ALIASES = {
    "mssv": {"mssv", "masv", "masinhvien", "masosinhvien", "studentid"},
    "full_name": {"hoten", "hovaten", "hotensv", "hotensinhvien", "tensinhvien", "fullname", "name"},
    "card_uid": {"carduid", "cardid", "uid", "uidthe", "mathe", "rfid", "rfiduid"},
    "cccd": {"cccd", "socccd", "cancuoc", "socancuoc", "cancuoccongdan", "socancuoccongdan"},
    "email": {"email", "mail", "thudientu"},
    "faculty": {"khoavien", "truongvien", "truong", "vien", "faculty"},
    "class_name": {"lop", "lophoc", "malop", "class", "classname"},
    "course_year": {"khoahoc", "nienkhoa", "courseyear"},
    "status": {"trangthai", "tinhtrang", "status"},
}
# "Khoa" và "Khóa" giống nhau khi bỏ dấu nhưng khác nghĩa, nên phải xét trước khi bỏ dấu
_HEADER_EXACT = {"khoa": "faculty", "khóa": "course_year", "khoá": "course_year"}

FIELD_LABELS = {
    "mssv": "MSSV",
    "full_name": "Họ tên",
    "card_uid": "Card UID",
    "cccd": "CCCD",
    "email": "Email",
    "faculty": "Khoa",
    "class_name": "Lớp",
    "course_year": "Khóa",
    "status": "Trạng thái",
}

_STATUS_VALUES = {
    "active": StudentStatus.ACTIVE,
    "unblocked": StudentStatus.ACTIVE,
    "hoatdong": StudentStatus.ACTIVE,
    "binhthuong": StudentStatus.ACTIVE,
    "blocked": StudentStatus.BLOCKED,
    "bichan": StudentStatus.BLOCKED,
    "chan": StudentStatus.BLOCKED,
    "camthi": StudentStatus.BLOCKED,
}

_SCIENTIFIC_NOTATION = re.compile(r"[0-9]+([.,][0-9]+)?[eE]\+?[0-9]+")


class ImportFileError(Exception):
    """File không đọc được hoặc thiếu cột bắt buộc. Nội dung là thông báo cho người dùng."""


@dataclass
class Cell:
    text: str
    # Ô kiểu số trong Excel, hoặc mọi ô trong CSV: số 0 đầu có thể đã bị mất
    may_have_lost_zeros: bool


@dataclass
class RowIssue:
    row: int
    mssv: str | None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class ImportResult:
    dry_run: bool
    total_rows: int = 0
    created: int = 0
    updated: int = 0
    error_rows: int = 0
    warning_rows: int = 0
    columns: dict[str, str] = field(default_factory=dict)
    ignored_columns: list[str] = field(default_factory=list)
    issues: list[RowIssue] = field(default_factory=list)
    preview: list[dict] = field(default_factory=list)


def _strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D"))
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def _simplify(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", _strip_accents(text).lower())


def field_for_header(header: str) -> str | None:
    exact = unicodedata.normalize("NFC", header).strip().lower()
    if exact in _HEADER_EXACT:
        return _HEADER_EXACT[exact]
    simplified = _simplify(header)
    return next((name for name, aliases in _HEADER_ALIASES.items() if simplified in aliases), None)


def _excel_cell(value) -> Cell:
    if value is None:
        return Cell("", False)
    if isinstance(value, bool):
        return Cell(str(value), False)
    if isinstance(value, int):
        return Cell(str(value), True)
    if isinstance(value, float):
        return Cell(str(int(value)) if value.is_integer() else str(value), True)
    return Cell(str(value).strip(), False)


def _read_excel(content: bytes) -> list[list[Cell]]:
    try:
        workbook = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except (InvalidFileException, zipfile.BadZipFile, KeyError, ValueError, OSError):
        raise ImportFileError("Không đọc được file Excel. Hãy lưu lại dưới dạng .xlsx.") from None
    try:
        rows = []
        for row in workbook.active.iter_rows(values_only=True):
            rows.append([_excel_cell(value) for value in row])
            if len(rows) > MAX_ROWS + HEADER_SEARCH_ROWS:
                break
        return rows
    finally:
        workbook.close()


def _decode_csv(content: bytes) -> str:
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Excel trên Windows tiếng Việt có thể lưu CSV bằng bảng mã này
        return content.decode("cp1258", errors="replace")


def _read_csv(content: bytes) -> list[list[Cell]]:
    text = _decode_csv(content)
    first_line = next((line for line in text.splitlines() if line.strip()), "")
    delimiter = max(",;\t", key=first_line.count)
    try:
        rows = []
        for row in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter):
            rows.append([Cell(value.strip(), True) for value in row])
            if len(rows) > MAX_ROWS + HEADER_SEARCH_ROWS:
                break
        return rows
    except csv.Error:
        raise ImportFileError("Không đọc được file CSV.") from None


def _read_rows(filename: str, content: bytes) -> list[list[Cell]]:
    name = filename.lower()
    if name.endswith(".xlsx"):
        return _read_excel(content)
    if name.endswith(".csv"):
        return _read_csv(content)
    if name.endswith(".xls"):
        raise ImportFileError("Không hỗ trợ file .xls. Hãy mở bằng Excel và lưu lại dưới dạng .xlsx.")
    raise ImportFileError("Chỉ nhận file .xlsx hoặc .csv.")


def _find_header(rows: list[list[Cell]]) -> tuple[int, dict[int, str], list[str]]:
    """Tìm dòng tiêu đề trong các dòng đầu, vì file có thể có dòng tên danh sách ở trên."""
    for index, row in enumerate(rows[:HEADER_SEARCH_ROWS]):
        mapped = {
            position: name
            for position, cell in enumerate(row)
            if cell.text and (name := field_for_header(cell.text))
        }
        if {"mssv", "full_name"} <= set(mapped.values()):
            fields = list(mapped.values())
            duplicated = sorted({name for name in fields if fields.count(name) > 1})
            if duplicated:
                labels = ", ".join(FIELD_LABELS[name] for name in duplicated)
                raise ImportFileError(f"File có nhiều cột cùng ý nghĩa: {labels}.")
            ignored = [
                cell.text for position, cell in enumerate(row) if cell.text and position not in mapped
            ]
            return index, mapped, ignored
    raise ImportFileError("Không tìm thấy dòng tiêu đề có đủ hai cột bắt buộc: MSSV và Họ tên.")


def _parse_cccd(cell: Cell, warnings: list[str]) -> str:
    """Trả về CCCD đã chuẩn hóa. Thông báo lỗi không bao giờ chứa số CCCD."""
    text = cell.text
    if _SCIENTIFIC_NOTATION.fullmatch(text):
        raise ValueError("CCCD bị Excel đổi sang dạng số khoa học. Hãy đặt cột CCCD ở dạng văn bản")
    # Mã tỉnh trên CCCD bắt đầu từ 001, nên Excel có thể làm mất tối đa 2 số 0 đầu
    if cell.may_have_lost_zeros and text.isascii() and text.isdigit() and len(text) in (10, 11):
        text = text.zfill(12)
        warnings.append(f"CCCD có vẻ đã mất số 0 ở đầu, đã tự thêm lại thành {mask_cccd(text)}")
    return validate_cccd(text)


def _parse_status(text: str) -> StudentStatus:
    status = _STATUS_VALUES.get(_simplify(text))
    if status is None:
        raise ValueError("Trạng thái không hợp lệ. Dùng ACTIVE hoặc BLOCKED")
    return status


def _parse_text(name: str, text: str) -> str:
    if len(text) > _MAX_TEXT_LENGTHS[name]:
        raise ValueError(f"{FIELD_LABELS[name]} dài quá {_MAX_TEXT_LENGTHS[name]} ký tự")
    return text


def _parse_row(cells: dict[str, Cell], issue: RowIssue) -> dict:
    """Kiểm tra từng ô. Ô trống không có trong kết quả, để không xóa dữ liệu đang có."""
    values = {}
    parsers = {
        "full_name": lambda cell: validate_full_name(cell.text),
        "card_uid": lambda cell: validate_card_uid(cell.text),
        "cccd": lambda cell: _parse_cccd(cell, issue.warnings),
        "email": lambda cell: validate_email(cell.text),
        "status": lambda cell: _parse_status(cell.text),
    }
    for name, cell in cells.items():
        if name == "mssv" or not cell.text:
            continue
        parser = parsers.get(name, lambda cell, name=name: _parse_text(name, cell.text))
        try:
            values[name] = parser(cell)
        except ValueError as exc:
            issue.errors.append(str(exc))
    return values


class _Importer:
    def __init__(self, db: Session, result: ImportResult) -> None:
        self.db = db
        self.result = result
        self.seen_mssv: dict[str, int] = {}
        self.seen_card_uid: dict[str, int] = {}
        self.seen_cccd_hash: dict[str, int] = {}

    def _check_conflicts(self, student: Student | None, mssv: str, values: dict, row: int, issue: RowIssue) -> None:
        if mssv in self.seen_mssv:
            issue.errors.append(f"MSSV lặp lại với dòng {self.seen_mssv[mssv]}")

        def owner_elsewhere(condition) -> str | None:
            query = select(Student.mssv).where(condition)
            if student is not None:
                query = query.where(Student.id != student.id)
            return self.db.scalar(query)

        if card_uid := values.get("card_uid"):
            if card_uid in self.seen_card_uid:
                issue.errors.append(f"Card UID trùng với dòng {self.seen_card_uid[card_uid]}")
            elif owner := owner_elsewhere(Student.card_uid == card_uid):
                issue.errors.append(f"Card UID đã được dùng cho MSSV {owner}")
        if cccd := values.get("cccd"):
            cccd_hash = cccd_lookup_hash(cccd)
            if cccd_hash in self.seen_cccd_hash:
                issue.errors.append(f"CCCD trùng với dòng {self.seen_cccd_hash[cccd_hash]}")
            elif owner := owner_elsewhere(Student.cccd_hash == cccd_hash):
                issue.errors.append(f"CCCD đã được dùng cho MSSV {owner}")

    def _save(self, student: Student | None, mssv: str, values: dict) -> Student:
        target = student or Student(mssv=mssv, full_name=values["full_name"])
        for name, value in values.items():
            if name == "cccd":
                set_student_cccd(target, value)
            else:
                setattr(target, name, value)
        # Savepoint: dòng lỗi ở bước này chỉ bỏ dòng đó, không ảnh hưởng các dòng khác
        with self.db.begin_nested():
            self.db.add(target)
            self.db.flush()
        return target

    def process(self, row: int, cells: dict[str, Cell]) -> None:
        result = self.result
        result.total_rows += 1
        mssv = cells["mssv"].text if "mssv" in cells else ""
        issue = RowIssue(row=row, mssv=mssv or None)

        try:
            validate_mssv(mssv)
        except ValueError as exc:
            issue.errors.append(str(exc))

        values = _parse_row(cells, issue)
        student = None
        if not issue.errors or mssv:
            student = self.db.scalar(select(Student).where(Student.mssv == mssv))
        if student is None and "full_name" not in values and not any("Họ tên" in e for e in issue.errors):
            issue.errors.append("Họ tên không được để trống với sinh viên mới")
        self._check_conflicts(student, mssv, values, row, issue)

        if not issue.errors:
            try:
                saved = self._save(student, mssv, values)
            except IntegrityError:
                # Student mới chưa vào session; student cũ cần nạp lại giá trị trong database
                if student is not None:
                    self.db.expire(student)
                issue.errors.append("Xung đột dữ liệu với dòng khác hoặc với dữ liệu đã có")
            else:
                self._record_saved(saved, student is None, mssv, values, row)

        self._record_issue(issue)

    def _record_saved(self, saved: Student, is_new: bool, mssv: str, values: dict, row: int) -> None:
        result = self.result
        self.seen_mssv[mssv] = row
        if "card_uid" in values:
            self.seen_card_uid[values["card_uid"]] = row
        if "cccd" in values:
            self.seen_cccd_hash[cccd_lookup_hash(values["cccd"])] = row
        if is_new:
            result.created += 1
        else:
            result.updated += 1
        if len(result.preview) < PREVIEW_ROWS:
            result.preview.append(
                {
                    "row": row,
                    "action": "create" if is_new else "update",
                    "mssv": saved.mssv,
                    "full_name": saved.full_name,
                    "card_uid": saved.card_uid,
                    "cccd_masked": mask_last4(saved.cccd_last4),
                    "class_name": saved.class_name,
                    "status": saved.status.value if saved.status else StudentStatus.ACTIVE.value,
                }
            )

    def _record_issue(self, issue: RowIssue) -> None:
        result = self.result
        if issue.errors:
            result.error_rows += 1
        if issue.warnings:
            result.warning_rows += 1
        if (issue.errors or issue.warnings) and len(result.issues) < MAX_ISSUE_ROWS:
            result.issues.append(issue)


def import_students(db: Session, filename: str, content: bytes, *, dry_run: bool) -> ImportResult:
    if len(content) > MAX_FILE_BYTES:
        raise ImportFileError(f"File lớn quá {MAX_FILE_BYTES // (1024 * 1024)} MB.")

    rows = _read_rows(filename, content)
    header_index, mapped, ignored = _find_header(rows)
    data_rows = rows[header_index + 1 :]
    if len(data_rows) > MAX_ROWS:
        raise ImportFileError(f"File có quá {MAX_ROWS} dòng.")

    result = ImportResult(
        dry_run=dry_run,
        columns={name: rows[header_index][position].text for position, name in mapped.items()},
        ignored_columns=ignored,
    )
    importer = _Importer(db, result)
    for offset, row in enumerate(data_rows):
        cells = {name: row[position] for position, name in mapped.items() if position < len(row)}
        if not any(cell.text for cell in cells.values()):
            continue
        # Số dòng tính từ 1, khớp với số dòng người dùng thấy trong Excel
        importer.process(header_index + offset + 2, cells)

    if dry_run:
        db.rollback()
    else:
        db.commit()
    return result


def build_template() -> bytes:
    """File mẫu: các cột định danh ở dạng văn bản để Excel không làm mất số 0 đầu."""
    headers = ["MSSV", "Họ tên", "Card UID", "CCCD", "Email", "Khoa", "Lớp", "Khóa", "Trạng thái"]
    text_columns = {"MSSV", "Card UID", "CCCD"}
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Sinh viên"
    sheet.append(headers)
    for position, header in enumerate(headers, start=1):
        letter = get_column_letter(position)
        sheet[f"{letter}1"].font = Font(bold=True)
        sheet.column_dimensions[letter].width = 24 if header in ("Họ tên", "Email", "Khoa") else 16
        if header in text_columns:
            for row in range(2, TEMPLATE_TEXT_ROWS + 2):
                sheet[f"{letter}{row}"].number_format = "@"
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
