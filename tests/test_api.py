import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
os.environ["DATABASE_URL"] = "sqlite:///./test_room_planner.db"

from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def auth_headers(email: str = "owner@example.com"):
    client.post(
        "/auth/register",
        json={"email": email, "full_name": "Room Owner", "password": "secret123"},
    )
    response = client.post("/auth/login", json={"email": email, "password": "secret123"})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_room(headers, name="Strategy Room", capacity=10, equipment=None):
    payload = {
        "name": name,
        "capacity": capacity,
        "floor": 3,
        "equipment": equipment or ["screen", "whiteboard"],
    }
    response = client.post("/rooms", json=payload, headers=headers)
    assert response.status_code == 201
    return response.json()


def test_register_login_and_me():
    headers = auth_headers()
    response = client.get("/auth/me", headers=headers)
    assert response.status_code == 200
    assert response.json()["email"] == "owner@example.com"


def test_rejects_invalid_login():
    auth_headers()
    response = client.post(
        "/auth/login",
        json={"email": "owner@example.com", "password": "wrong-password"},
    )
    assert response.status_code == 401


def test_room_crud():
    headers = auth_headers()
    room = create_room(headers, name="Focus 1", capacity=6, equipment=["projector", "whiteboard"])

    response = client.get("/rooms")
    assert response.status_code == 200
    assert any(item["name"] == "Focus 1" for item in response.json())

    response = client.get(f"/rooms/{room['id']}")
    assert response.status_code == 200
    assert response.json()["capacity"] == 6

    response = client.patch(f"/rooms/{room['id']}", json={"capacity": 8}, headers=headers)
    assert response.status_code == 200
    assert response.json()["capacity"] == 8

    response = client.delete(f"/rooms/{room['id']}", headers=headers)
    assert response.status_code == 204


def test_room_creation_requires_authentication():
    response = client.post(
        "/rooms",
        json={"name": "Private Room", "capacity": 4, "floor": 1, "equipment": []},
    )
    assert response.status_code == 403


def test_equipment_crud():
    headers = auth_headers()

    response = client.post("/equipment", json={"name": "TV"}, headers=headers)
    assert response.status_code == 201
    equipment = response.json()
    assert equipment["name"] == "tv"

    response = client.get("/equipment")
    assert response.status_code == 200
    assert any(item["name"] == "tv" for item in response.json())

    response = client.get(f"/equipment/{equipment['id']}")
    assert response.status_code == 200
    assert response.json()["name"] == "tv"

    response = client.patch(f"/equipment/{equipment['id']}", json={"name": "Camera"}, headers=headers)
    assert response.status_code == 200
    assert response.json()["name"] == "camera"

    response = client.delete(f"/equipment/{equipment['id']}", headers=headers)
    assert response.status_code == 204


def test_reservation_crud_and_conflict_validation():
    headers = auth_headers()
    room = create_room(headers)
    base = datetime.utcnow().replace(hour=10, minute=0, second=0, microsecond=0) + timedelta(days=1)

    response = client.post(
        "/reservations",
        json={
            "title": "Planning",
            "start_at": base.isoformat(),
            "end_at": (base + timedelta(hours=1)).isoformat(),
            "attendees_count": 6,
            "room_id": room["id"],
        },
        headers=headers,
    )
    assert response.status_code == 201
    reservation = response.json()

    conflict = client.post(
        "/reservations",
        json={
            "title": "Overlapping meeting",
            "start_at": (base + timedelta(minutes=30)).isoformat(),
            "end_at": (base + timedelta(hours=2)).isoformat(),
            "attendees_count": 5,
            "room_id": room["id"],
        },
        headers=headers,
    )
    assert conflict.status_code == 409

    response = client.patch(
        f"/reservations/{reservation['id']}",
        json={"title": "Updated planning"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["title"] == "Updated planning"

    response = client.delete(f"/reservations/{reservation['id']}", headers=headers)
    assert response.status_code == 204


def test_reservation_rejects_room_over_capacity():
    headers = auth_headers()
    room = create_room(headers, capacity=3)
    base = datetime.utcnow().replace(hour=12, minute=0, second=0, microsecond=0) + timedelta(days=1)

    response = client.post(
        "/reservations",
        json={
            "title": "Too many people",
            "start_at": base.isoformat(),
            "end_at": (base + timedelta(hours=1)).isoformat(),
            "attendees_count": 5,
            "room_id": room["id"],
        },
        headers=headers,
    )
    assert response.status_code == 422


def test_optimizer_suggests_available_room_with_required_equipment():
    headers = auth_headers()
    room = create_room(headers, name="Optimizer Room", capacity=10, equipment=["screen", "whiteboard"])
    base = datetime.utcnow().replace(hour=10, minute=0, second=0, microsecond=0) + timedelta(days=1)

    response = client.post(
        "/optimizer/suggest",
        json={
            "attendees_count": 6,
            "duration_minutes": 45,
            "earliest_start": base.isoformat(),
            "latest_end": (base + timedelta(hours=4)).isoformat(),
            "required_equipment": ["screen"],
            "limit": 2,
        },
        headers=headers,
    )
    assert response.status_code == 200
    suggestions = response.json()["suggestions"]
    assert len(suggestions) >= 1
    assert suggestions[0]["room_id"] == room["id"]
