from fastapi import APIRouter

from app.api import forecast, health, live, map, storm, telemetry, weather

api_router = APIRouter()
for name, module in (
    ("live", live),
    ("telemetry", telemetry),
    ("forecast", forecast),
    ("weather", weather),
    ("map", map),
    ("storm", storm),
    ("health", health),
):
    api_router.include_router(module.router, tags=[name])
