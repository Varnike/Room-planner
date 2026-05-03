from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import User
from app.schemas import SuggestRequest, SuggestResponse
from app.services.scheduler import build_suggestions

router = APIRouter(prefix="/optimizer", tags=["optimizer"])


@router.post("/suggest", response_model=SuggestResponse)
def suggest_room(
    payload: SuggestRequest,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    if payload.latest_end <= payload.earliest_start:
        raise HTTPException(status_code=422, detail="latest_end must be later than earliest_start")
    suggestions = build_suggestions(
        db=db,
        attendees_count=payload.attendees_count,
        duration_minutes=payload.duration_minutes,
        earliest_start=payload.earliest_start,
        latest_end=payload.latest_end,
        required_equipment=payload.required_equipment,
        limit=payload.limit,
    )

    return SuggestResponse(
        suggestions=[
            {
                "room_id": item.room_id,
                "room_name": item.room_name,
                "start_at": item.start_at,
                "end_at": item.end_at,
                "score": item.score,
                "reasons": item.reasons,
            }
            for item in suggestions
        ]
    )
