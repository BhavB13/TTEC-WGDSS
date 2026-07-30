from fastapi import APIRouter, HTTPException, Query

from app.api.shared_services import dashboard_service
from app.core.config import settings
from app.schemas.recommendation import RecommendationResponse
from app.services.grid_service import GridDataValidationError

router = APIRouter()


@router.get(
    "/recommendations",
    response_model=RecommendationResponse,
)
async def get_recommendation(
    latitude: float = Query(default=settings.DEFAULT_LATITUDE, ge=-90, le=90),
    longitude: float = Query(default=settings.DEFAULT_LONGITUDE, ge=-180, le=180),
) -> RecommendationResponse:
    """
    Generate a recommendation using provider and service layers.
    """

    try:
        snapshot = await dashboard_service.get_snapshot(
            latitude=latitude,
            longitude=longitude,
        )
    except GridDataValidationError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return snapshot.recommendation
