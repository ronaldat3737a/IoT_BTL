import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..identifiers import is_valid_cccd, normalize_card_uid
from ..models import Student, StudentStatus, User
from ..pii import CccdDecryptError, cccd_lookup_hash, decrypt_student_cccd, set_student_cccd
from ..schemas import CccdOut, StudentCreate, StudentOut, StudentPage, StudentUpdate
from ..security import get_current_user

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/students", tags=["Sinh viên"], dependencies=[Depends(get_current_user)])


def get_student_or_404(db: Session, mssv: str) -> Student:
    student = db.scalar(select(Student).where(Student.mssv == mssv))
    if student is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Không tìm thấy sinh viên")
    return student


def ensure_identifiers_available(
    db: Session,
    *,
    card_uid: str | None = None,
    cccd: str | None = None,
    exclude_student_id: int | None = None,
) -> None:
    """Báo lỗi rõ ràng khi Card UID hoặc CCCD đã thuộc về sinh viên khác."""

    def taken(condition) -> Student | None:
        query = select(Student).where(condition)
        if exclude_student_id is not None:
            query = query.where(Student.id != exclude_student_id)
        return db.scalar(query)

    if card_uid and (owner := taken(Student.card_uid == card_uid)):
        raise HTTPException(status.HTTP_409_CONFLICT, detail=f"Card UID đã được dùng cho MSSV {owner.mssv}")
    if cccd and (owner := taken(Student.cccd_hash == cccd_lookup_hash(cccd))):
        raise HTTPException(status.HTTP_409_CONFLICT, detail=f"CCCD đã được dùng cho MSSV {owner.mssv}")


def commit_or_conflict(db: Session) -> None:
    # Hai request cùng lúc vẫn có thể vượt qua bước kiểm tra, unique constraint là chốt cuối
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail="MSSV, Card UID hoặc CCCD đã tồn tại") from None


@router.get("", response_model=StudentPage)
def list_students(
    search: str | None = Query(default=None, max_length=100),
    status_filter: StudentStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    db: Session = Depends(get_db),
) -> StudentPage:
    conditions = []
    if search and (term := search.strip()):
        pattern = f"%{term}%"
        matches = [
            Student.mssv.ilike(pattern),
            Student.full_name.ilike(pattern),
            Student.class_name.ilike(pattern),
            Student.card_uid.ilike(f"%{normalize_card_uid(term)}%"),
        ]
        # CCCD chỉ tra được khi nhập đủ 12 số, vì trong database không có dạng rõ
        if is_valid_cccd(term):
            matches.append(Student.cccd_hash == cccd_lookup_hash(term))
        conditions.append(or_(*matches))
    if status_filter:
        conditions.append(Student.status == status_filter)

    total = db.scalar(select(func.count()).select_from(Student).where(*conditions))
    students = db.scalars(
        select(Student)
        .where(*conditions)
        .order_by(Student.mssv)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return StudentPage(
        items=[StudentOut.from_student(student) for student in students],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
def create_student(body: StudentCreate, db: Session = Depends(get_db)) -> StudentOut:
    if db.scalar(select(Student.id).where(Student.mssv == body.mssv)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=f"MSSV {body.mssv} đã tồn tại")
    ensure_identifiers_available(db, card_uid=body.card_uid, cccd=body.cccd)

    student = Student(**body.model_dump(exclude={"cccd"}))
    set_student_cccd(student, body.cccd)
    db.add(student)
    commit_or_conflict(db)
    return StudentOut.from_student(student)


@router.get("/{mssv}", response_model=StudentOut)
def get_student(mssv: str, db: Session = Depends(get_db)) -> StudentOut:
    return StudentOut.from_student(get_student_or_404(db, mssv))


@router.get("/{mssv}/cccd", response_model=CccdOut)
def reveal_cccd(
    mssv: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> CccdOut:
    """Trả về CCCD đầy đủ. Đây là cách duy nhất để xem số này, và mỗi lần xem đều được ghi log."""
    student = get_student_or_404(db, mssv)
    try:
        cccd = decrypt_student_cccd(student)
    except CccdDecryptError:
        log.error("Khong giai ma duoc CCCD cua MSSV %s: kiem tra CCCD_FERNET_KEY", mssv)
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Không giải mã được CCCD. Khóa CCCD_FERNET_KEY có thể đã bị đổi.",
        ) from None
    if cccd is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Sinh viên này chưa có CCCD")
    log.info("Giao vien id=%s xem CCCD cua MSSV %s", user.id, mssv)
    return CccdOut(cccd=cccd)


@router.put("/{mssv}", response_model=StudentOut)
def update_student(mssv: str, body: StudentUpdate, db: Session = Depends(get_db)) -> StudentOut:
    student = get_student_or_404(db, mssv)
    changes = body.model_dump(exclude_unset=True)
    ensure_identifiers_available(
        db,
        card_uid=changes.get("card_uid"),
        cccd=changes.get("cccd"),
        exclude_student_id=student.id,
    )

    if "cccd" in changes:
        set_student_cccd(student, changes.pop("cccd"))
    for field, value in changes.items():
        # Họ tên và trạng thái là bắt buộc, không cho xóa
        if value is None and field in ("full_name", "status"):
            continue
        setattr(student, field, value)
    commit_or_conflict(db)
    return StudentOut.from_student(student)


@router.delete("/{mssv}", status_code=status.HTTP_204_NO_CONTENT)
def delete_student(mssv: str, db: Session = Depends(get_db)) -> None:
    db.delete(get_student_or_404(db, mssv))
    db.commit()
