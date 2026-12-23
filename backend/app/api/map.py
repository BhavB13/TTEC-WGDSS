import asyncio

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from app.services.map_service import MapService, MapUnavailable

router = APIRouter(prefix="/map")
service = MapService()


class WindPoint(BaseModel):
    latitude: float
    longitude: float
    speed_kmh: float
    from_degrees: float


@router.get("/tiles/{layer}/{z}/{x}/{y}", response_class=Response)
async def get_tile(layer: str, z: int, x: int, y: int) -> Response:
    try:
        source, content = await asyncio.to_thread(service.tile, layer, z, x, y)
    except KeyError as exc:
        raise HTTPException(404, "No such map picture") from exc
    except MapUnavailable as exc:
        raise HTTPException(503, "Map pictures are not available") from exc
    return Response(
        content,
        media_type=source.media_type,
        headers={"Cache-Control": f"private, max-age={min(source.keep_seconds, 86_400)}"},
    )


@router.get("/wind", response_model=list[WindPoint])
async def get_wind() -> list[dict]:
    try:
        return await asyncio.to_thread(service.wind)
    except MapUnavailable as exc:
        raise HTTPException(503, "Wind flow is not available") from exc
