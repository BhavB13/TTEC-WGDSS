from datetime import date

from fastapi import APIRouter, HTTPException, Query

from app.api.shared_services import dashboard_service
from app.core.config import settings
from app.schemas.dashboard import DashboardSnapshotResponse
from app.services.grid_service import GridDataValidationError

router = APIRouter()


@router.get(
    "/dashboard/snapshot",
    response_model=DashboardSnapshotResponse,
)
async def get_dashboard_snapshot(
    latitude: float = Query(default=settings.DEFAULT_LATITUDE, ge=-90, le=90),
    longitude: float = Query(default=settings.DEFAULT_LONGITUDE, ge=-180, le=180),
    days: int = Query(default=7, ge=1, le=14),
    force_refresh: bool = Query(default=False),
    selected_date: date | None = Query(default=None),
) -> DashboardSnapshotResponse:
    try:
        return await dashboard_service.get_snapshot(
            latitude=latitude,
            longitude=longitude,
            days=days,
            force_refresh=force_refresh,
            selected_date=selected_date,
        )
    except GridDataValidationError as exc:
        # Upstream telemetry failed validation. This is a bad-gateway
        # condition, not an internal fault.
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except RuntimeError as exc:
        # A required upstream source is unavailable and no cached value exists.
        raise HTTPException(status_code=503, detail=str(exc)) from exc
