from dataclasses import asdict

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..import_service import MAX_FILE_BYTES, ImportFileError, build_template, import_students
from ..schemas import ImportResultOut
from ..security import get_current_user

# Phải đăng ký trước router sinh viên, nếu không "import-template" sẽ bị hiểu là một MSSV
router = APIRouter(prefix="/api/students", tags=["Sinh viên"], dependencies=[Depends(get_current_user)])

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get("/import-template")
def download_template() -> Response:
    return Response(
        content=build_template(),
        media_type=XLSX_MEDIA_TYPE,
        headers={"Content-Disposition": 'attachment; filename="mau-danh-sach-sinh-vien.xlsx"'},
    )


@router.post("/import", response_model=ImportResultOut)
def import_file(
    file: UploadFile = File(...),
    dry_run: bool = Query(default=True, description="true: chỉ xem trước, không lưu"),
    db: Session = Depends(get_db),
) -> dict:
    # Đọc dư 1 byte để nhận ra file quá lớn mà không phải đọc hết
    content = file.file.read(MAX_FILE_BYTES + 1)
    try:
        return asdict(import_students(db, file.filename or "", content, dry_run=dry_run))
    except ImportFileError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from None
