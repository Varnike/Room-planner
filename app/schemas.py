from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=6, max_length=80)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    is_active: bool


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class EquipmentBase(BaseModel):
    name: str = Field(min_length=2, max_length=80)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return value.strip().lower()


class EquipmentCreate(EquipmentBase):
    pass


class EquipmentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if value is None:
            return value
        return value.strip().lower()


class EquipmentRead(EquipmentBase):
    model_config = ConfigDict(from_attributes=True)

    id: int


class RoomBase(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    capacity: int = Field(ge=1, le=200)
    floor: int = Field(ge=-5, le=100)
    notes: str | None = Field(default=None, max_length=500)
    equipment: list[str] = Field(default_factory=list)

    @field_validator("equipment")
    @classmethod
    def normalize_equipment(cls, value: list[str]) -> list[str]:
        cleaned = []
        for item in value:
            name = item.strip().lower()
            if name and name not in cleaned:
                cleaned.append(name)
        return cleaned


class RoomCreate(RoomBase):
    pass


class RoomUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    capacity: int | None = Field(default=None, ge=1, le=200)
    floor: int | None = Field(default=None, ge=-5, le=100)
    notes: str | None = Field(default=None, max_length=500)
    is_active: bool | None = None
    equipment: list[str] | None = None


class RoomRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    capacity: int
    floor: int
    is_active: bool
    notes: str | None
    equipment: list[EquipmentRead]


class ReservationBase(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    start_at: datetime
    end_at: datetime
    attendees_count: int = Field(ge=1, le=200)
    room_id: int

    @field_validator("end_at")
    @classmethod
    def end_after_start(cls, value: datetime, info):
        start_at = info.data.get("start_at")
        if start_at and value <= start_at:
            raise ValueError("end_at must be later than start_at")
        return value


class ReservationCreate(ReservationBase):
    pass


class ReservationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=180)
    start_at: datetime | None = None
    end_at: datetime | None = None
    attendees_count: int | None = Field(default=None, ge=1, le=200)
    room_id: int | None = None


class ReservationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    start_at: datetime
    end_at: datetime
    attendees_count: int
    room_id: int
    owner_id: int


class SuggestRequest(BaseModel):
    attendees_count: int = Field(ge=1, le=200)
    duration_minutes: int = Field(ge=15, le=480)
    earliest_start: datetime
    latest_end: datetime
    required_equipment: list[str] = Field(default_factory=list)
    limit: int = Field(default=3, ge=1, le=10)


class Suggestion(BaseModel):
    room_id: int
    room_name: str
    start_at: datetime
    end_at: datetime
    score: float
    reasons: list[str]


class SuggestResponse(BaseModel):
    suggestions: list[Suggestion]
