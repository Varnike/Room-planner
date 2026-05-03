import os
from datetime import datetime, timedelta

os.environ["DATABASE_URL"] = "sqlite:///./test_room_planner.db"

from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def setup_module():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def auth_headers():
    client.post(
        "/auth/register",
        json={"email": "owner@example.com", "full_name": "Room Owner", "password": "secret123"},
    )
    response = client.post("/auth/login", json={"email": "owner@example.com", "password": "secret123"})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_register_login_and_me():
    headers = auth_headers()
    response = client.get("/auth/me", headers=headers)
    assert response.status_code == 200
    assert response.json()["email"] == "owner@example.com"


def test_room_crud():
    headers = auth_headers()
    response = client.post(
        "/rooms",
        json={"name": "Focus 1", "capacity": 6, "floor": 2, "equipment": ["projector", "whiteboard"]},
        headers=headers,
    )
    assert response.status_code in (201, 409)

    response = client.get("/rooms")
    assert response.status_code == 200
    assert any(room["name"] == "Focus 1" for room in response.json())


def test_reservation_and_optimizer():
    headers = auth_headers()
    room_response = client.post(
        "/rooms",
        json={"name": "Strategy Room", "capacity": 10, "floor": 3, "equipment": ["screen", "whiteboard"]},
        headers=headers,
    )
    room = room_response.json() if room_response.status_code == 201 else client.get("/rooms").json()[-1]
    base = datetime.utcnow().replace(hour=10, minute=0, second=0, microsecond=0) + timedelta(days=1)

    response = client.post(
        "/reservations",
        json={
            "title": "Planning",
            "start_at": base.isoformat(),
            "end_at": (base + timedelta(hours=1)).isoformat(),
            "attendees_count": 5,
            "room_id": room["id"],
        },
        headers=headers,
    )
    assert response.status_code in (201, 409)

    response = client.post(
        "/optimizer/suggest",
        json={
            "attendees_count": 6,
            "duration_minutes": 45,
            "earliest_start": (base + timedelta(hours=1)).isoformat(),
            "latest_end": (base + timedelta(hours=4)).isoformat(),
            "required_equipment": ["screen"],
            "limit": 2,
        },
        headers=headers,
    )
    assert response.status_code == 200
    assert len(response.json()["suggestions"]) >= 1
