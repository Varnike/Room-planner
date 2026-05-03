from fastapi import FastAPI

from app.db import Base, engine
from app.routers import auth, equipment, optimizer, reservations, rooms

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Room Planner API",
    version="1.0.0",
    description="REST-сервис для бронирования переговорных и подбора оптимального слота.",
)

app.include_router(auth.router)
app.include_router(rooms.router)
app.include_router(equipment.router)
app.include_router(reservations.router)
app.include_router(optimizer.router)


@app.get("/health", tags=["system"])
def health_check():
    return {"status": "ok"}
