from fastapi import APIRouter, HTTPException

from app.schemas.generation import GridStatusResponse
from app.services.grid_service import GridDataValidationError, GridService

router = APIRouter()

grid_service = GridService()


@router.get(
    "/grid/status",
    response_model=GridStatusResponse,
)
async def get_grid_status() -> GridStatusResponse:

    try:
        status = await grid_service.get_grid_status()
    except GridDataValidationError as exc:
        # The configured grid provider returned telemetry that failed
        # validation. Report it as an upstream fault, not an internal error.
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return GridStatusResponse(**status)
