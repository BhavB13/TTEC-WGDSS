import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.database.session import SessionLocal

router = APIRouter()


class HealthResponse(BaseModel):
    status: str
    timestamp: datetime
    database: str


def _database() -> str:
    try:
        with SessionLocal() as session:
            session.execute(select(1))
    except SQLAlchemyError:
        return "unavailable"
    return "available"


@router.get("/health", response_model=HealthResponse)
async def health_check(response: Response) -> HealthResponse:
    """Whether WGDSS itself can work. Readings are reported by /telemetry/status."""

    database = await asyncio.to_thread(_database)
    healthy = database == "available"
    if not healthy:
        response.status_code = 503
    return HealthResponse(
        status="healthy" if healthy else "unhealthy",
        timestamp=datetime.now(timezone.utc),
        database=database,
    )
