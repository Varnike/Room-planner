from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import Equipment, Room, User
from app.schemas import RoomCreate, RoomRead, RoomUpdate

router = APIRouter(prefix="/rooms", tags=["rooms"])


def get_or_create_equipment(db: Session, names: list[str]) -> list[Equipment]:
    items = []
    for name in names:
        equipment = db.query(Equipment).filter(Equipment.name == name).first()
        if not equipment:
            equipment = Equipment(name=name)
            db.add(equipment)
            db.flush()
        items.append(equipment)
    return items


@router.get("", response_model=list[RoomRead])
def list_rooms(db: Session = Depends(get_db)):
    return db.query(Room).order_by(Room.id).all()


@router.post("", response_model=RoomRead, status_code=status.HTTP_201_CREATED)
def create_room(
    payload: RoomCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    existing_room = db.query(Room).filter(Room.name == payload.name).first()
    if existing_room:
        raise HTTPException(status_code=409, detail="Room with this name already exists")
    room = Room(name=payload.name, capacity=payload.capacity, floor=payload.floor, notes=payload.notes)
    room.equipment = get_or_create_equipment(db, payload.equipment)
    db.add(room)
    db.commit()
    db.refresh(room)
    return room


@router.get("/{room_id}", response_model=RoomRead)
def get_room(room_id: int, db: Session = Depends(get_db)):
    room = db.get(Room, room_id)
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    return room


@router.patch("/{room_id}", response_model=RoomRead)
def update_room(
    room_id: int,
    payload: RoomUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    room = db.get(Room, room_id)
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    data = payload.model_dump(exclude_unset=True)
    equipment = data.pop("equipment", None)
    for field, value in data.items():
        setattr(room, field, value)
    if equipment is not None:
        room.equipment = get_or_create_equipment(db, equipment)
    db.commit()
    db.refresh(room)
    return room


@router.delete("/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_room(
    room_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    room = db.get(Room, room_id)
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    db.delete(room)
    db.commit()
