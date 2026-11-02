from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import Device, ExamRoom
from ..schemas import DeviceAssign, DeviceCreate, DeviceOut, DeviceUpdate
from ..security import get_current_user

router = APIRouter(prefix="/api/devices", tags=["Thiết bị"], dependencies=[Depends(get_current_user)])


def get_device_or_404(db: Session, device_pk: int) -> Device:
    device = db.get(Device, device_pk, options=[joinedload(Device.assigned_room)])
    if device is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Không tìm thấy thiết bị")
    return device


@router.get("", response_model=list[DeviceOut])
def list_devices(db: Session = Depends(get_db)) -> list[DeviceOut]:
    devices = db.scalars(
        select(Device).options(joinedload(Device.assigned_room)).order_by(Device.device_id)
    ).all()
    return [DeviceOut.from_device(device) for device in devices]


@router.post("", response_model=DeviceOut, status_code=status.HTTP_201_CREATED)
def create_device(body: DeviceCreate, db: Session = Depends(get_db)) -> DeviceOut:
    device = Device(device_id=body.device_id, name=body.name)
    db.add(device)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail=f"Thiết bị {body.device_id} đã tồn tại"
        ) from None
    return DeviceOut.from_device(device)


@router.put("/{device_pk}", response_model=DeviceOut)
def update_device(device_pk: int, body: DeviceUpdate, db: Session = Depends(get_db)) -> DeviceOut:
    device = get_device_or_404(db, device_pk)
    device.name = body.name
    db.commit()
    return DeviceOut.from_device(device)


@router.put("/{device_pk}/room", response_model=DeviceOut)
def assign_room(device_pk: int, body: DeviceAssign, db: Session = Depends(get_db)) -> DeviceOut:
    device = get_device_or_404(db, device_pk)
    if body.room_id is not None and db.get(ExamRoom, body.room_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Không tìm thấy phòng thi")
    device.assigned_room_id = body.room_id
    db.commit()
    db.refresh(device)
    return DeviceOut.from_device(device)


@router.delete("/{device_pk}", status_code=status.HTTP_204_NO_CONTENT)
def delete_device(device_pk: int, db: Session = Depends(get_db)) -> None:
    db.delete(get_device_or_404(db, device_pk))
    db.commit()
