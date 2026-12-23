from fastapi import APIRouter, Depends

from app.access.guard import signed_in
from app.api import access, admin, forecast, health, live, map, storm, telemetry, weather

api_router = APIRouter()
# The only routes that work without signing in.
api_router.include_router(health.router, tags=["health"])
api_router.include_router(access.public, tags=["access"])
for name, module in (
    ("access", access),
    ("admin", admin),
    ("live", live),
    ("telemetry", telemetry),
    ("forecast", forecast),
    ("weather", weather),
    ("map", map),
    ("storm", storm),
):
    api_router.include_router(module.router, tags=[name], dependencies=[Depends(signed_in)])
