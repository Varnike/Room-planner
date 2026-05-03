from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from app.models import Reservation, Room

STEP_MINUTES = 15


@dataclass
class Candidate:
    room_id: int
    room_name: str
    start_at: datetime
    end_at: datetime
    score: float
    reasons: list[str]


def overlaps(start_at: datetime, end_at: datetime):
    return and_(Reservation.start_at < end_at, Reservation.end_at > start_at)


def room_is_free(db: Session, room_id: int, start_at: datetime, end_at: datetime) -> bool:
    busy = db.query(Reservation.id).filter(
        Reservation.room_id == room_id,
        overlaps(start_at, end_at),
    ).first()
    return busy is None


def daily_room_load(db: Session, room_id: int, day: datetime) -> int:
    day_start = day.replace(hour=0, minute=0, second=0, microsecond=0)
    day_end = day_start + timedelta(days=1)
    total = db.query(func.count(Reservation.id)).filter(
        Reservation.room_id == room_id,
        Reservation.start_at >= day_start,
        Reservation.start_at < day_end,
    ).scalar()
    return int(total or 0)


def build_suggestions(
    db: Session,
    attendees_count: int,
    duration_minutes: int,
    earliest_start: datetime,
    latest_end: datetime,
    required_equipment: list[str],
    limit: int,
) -> list[Candidate]:
    duration = timedelta(minutes=duration_minutes)
    required = {name.strip().lower() for name in required_equipment if name.strip()}
    rooms = db.query(Room).filter(Room.is_active.is_(True), Room.capacity >= attendees_count).all()
    candidates: list[Candidate] = []

    for room in rooms:
        equipment = {item.name.lower() for item in room.equipment}
        if not required.issubset(equipment):
            continue

        current = earliest_start
        while current + duration <= latest_end:
            end_at = current + duration
            if room_is_free(db, room.id, current, end_at):
                extra_seats = room.capacity - attendees_count
                capacity_score = max(0, 40 - extra_seats)
                equipment_score = 25 - max(0, len(equipment - required)) * 2
                time_score = max(0, 20 - int((current - earliest_start).total_seconds() // 1800))
                load_score = max(0, 15 - daily_room_load(db, room.id, current) * 3)
                score = round(capacity_score + equipment_score + time_score + load_score, 2)
                reasons = [
                    f"подходит по вместимости: {room.capacity} мест",
                    f"есть оборудование: {', '.join(sorted(required)) or 'без особых требований'}",
                    "свободный временной слот",
                ]
                candidates.append(Candidate(room.id, room.name, current, end_at, score, reasons))
            current += timedelta(minutes=STEP_MINUTES)

    candidates.sort(key=lambda item: (-item.score, item.start_at, item.room_name))
    return candidates[:limit]
