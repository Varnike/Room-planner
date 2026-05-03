from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import Reservation, Room, User
from app.schemas import ReservationCreate, ReservationRead, ReservationUpdate
from app.services.scheduler import overlaps

router = APIRouter(prefix="/reservations", tags=["reservations"])


def validate_room_and_window(db: Session, room_id: int, start_at, end_at, attendees_count: int, reservation_id: int | None = None):
    room = db.get(Room, room_id)
    if not room or not room.is_active:
        raise HTTPException(status_code=404, detail="Active room not found")
    if attendees_count > room.capacity:
        raise HTTPException(status_code=422, detail="Attendees count is greater than room capacity")
    query = db.query(Reservation).filter(Reservation.room_id == room_id, overlaps(start_at, end_at))
    if reservation_id is not None:
        query = query.filter(Reservation.id != reservation_id)
    if query.first():
        raise HTTPException(status_code=409, detail="Room is already booked for this period")


@router.get("", response_model=list[ReservationRead])
def list_reservations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(Reservation).filter(Reservation.owner_id == current_user.id).order_by(Reservation.start_at).all()


@router.post("", response_model=ReservationRead, status_code=status.HTTP_201_CREATED)
def create_reservation(
    payload: ReservationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    validate_room_and_window(db, payload.room_id, payload.start_at, payload.end_at, payload.attendees_count)
    reservation = Reservation(**payload.model_dump(), owner_id=current_user.id)
    db.add(reservation)
    db.commit()
    db.refresh(reservation)
    return reservation


@router.get("/{reservation_id}", response_model=ReservationRead)
def get_reservation(
    reservation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reservation = db.get(Reservation, reservation_id)
    if not reservation or reservation.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Reservation not found")
    return reservation


@router.patch("/{reservation_id}", response_model=ReservationRead)
def update_reservation(
    reservation_id: int,
    payload: ReservationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reservation = db.get(Reservation, reservation_id)
    if not reservation or reservation.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Reservation not found")
    data = payload.model_dump(exclude_unset=True)
    start_at = data.get("start_at", reservation.start_at)
    end_at = data.get("end_at", reservation.end_at)
    room_id = data.get("room_id", reservation.room_id)
    attendees_count = data.get("attendees_count", reservation.attendees_count)
    if end_at <= start_at:
        raise HTTPException(status_code=422, detail="end_at must be later than start_at")
    validate_room_and_window(db, room_id, start_at, end_at, attendees_count, reservation.id)
    for field, value in data.items():
        setattr(reservation, field, value)
    db.commit()
    db.refresh(reservation)
    return reservation


@router.delete("/{reservation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_reservation(
    reservation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reservation = db.get(Reservation, reservation_id)
    if not reservation or reservation.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Reservation not found")
    db.delete(reservation)
    db.commit()
