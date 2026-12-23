"""Map pictures and wind, fetched once by the server for every screen.

Viewer PCs therefore need no internet access. Only the addresses below are used.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass

import requests

from app.core.config import settings
from app.forecasting.weather import with_key

logger = logging.getLogger(__name__)

_GIBS = "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best"


@dataclass(frozen=True)
class Layer:
    url: str
    media_type: str
    deepest_zoom: int
    keep_seconds: int


LAYERS = {
    # OpenStreetMap asks that pictures are kept for at least a week.
    "street": Layer(
        "https://tile.openstreetmap.org/{z}/{x}/{y}.png", "image/png", 19, 7 * 86_400
    ),
    "satellite": Layer(
        f"{_GIBS}/BlueMarble_ShadedRelief_Bathymetry/default/"
        "GoogleMapsCompatible_Level8/{z}/{y}/{x}.jpeg",
        "image/jpeg",
        8,
        7 * 86_400,
    ),
    "cloud": Layer(
        f"{_GIBS}/GOES-East_ABI_Band13_Clean_Infrared/default/default/"
        "GoogleMapsCompatible_Level6/{z}/{y}/{x}.png",
        "image/png",
        6,
        600,
    ),
    "rain": Layer(
        f"{_GIBS}/IMERG_Precipitation_Rate_30min/default/default/"
        "GoogleMapsCompatible_Level6/{z}/{y}/{x}.png",
        "image/png",
        6,
        600,
    ),
}
TIMEOUT = (4, 10)
MAX_TILE_BYTES = 2_000_000
CACHE_BYTES = 150_000_000
WIND_SECONDS = 900
RETRY_SECONDS = 30


class MapUnavailable(RuntimeError):
    pass


class MapService:
    def __init__(self, get=requests.get, clock=time.monotonic) -> None:
        self._get = get
        self._clock = clock
        self._lock = threading.Lock()
        self._tiles: OrderedDict[tuple, tuple[float, bytes]] = OrderedDict()
        self._size = 0
        self._failed: dict[object, float] = {}
        self._wind_lock = threading.Lock()
        self._wind: tuple[float, list[dict]] | None = None

    def tile(self, name: str, z: int, x: int, y: int) -> tuple[Layer, bytes]:
        layer = LAYERS.get(name)
        if layer is None or not 0 <= z <= layer.deepest_zoom:
            raise KeyError(name)
        if not (0 <= x < 2**z and 0 <= y < 2**z):
            raise KeyError(name)
        key, now = (name, z, x, y), self._clock()
        with self._lock:
            kept = self._tiles.get(key)
            if kept is not None:
                self._tiles.move_to_end(key)
                if now - kept[0] < layer.keep_seconds:
                    return layer, kept[1]
        content = None
        if now >= self._failed.get(name, 0):
            content = self._fetch(name, layer, z, x, y)
        if content is None:
            # An old base map is still right. Old cloud would mislead.
            if kept is not None and layer.keep_seconds > 86_400:
                return layer, kept[1]
            raise MapUnavailable(name)
        with self._lock:
            old = self._tiles.pop(key, None)
            self._size += len(content) - (len(old[1]) if old else 0)
            self._tiles[key] = (now, content)
            while self._size > CACHE_BYTES:
                self._size -= len(self._tiles.popitem(last=False)[1][1])
        return layer, content

    def _fetch(self, name: str, layer: Layer, z: int, x: int, y: int) -> bytes | None:
        try:
            response = self._get(
                layer.url.format(z=z, x=x, y=y),
                headers={"User-Agent": settings.MAP_USER_AGENT},
                timeout=TIMEOUT,
                stream=True,
            )
            with response:
                right_type = response.headers.get("Content-Type", "").startswith("image/")
                if response.status_code != 200 or not right_type:
                    return None
                content = bytearray()
                for part in response.iter_content(65_536):
                    content += part
                    if len(content) > MAX_TILE_BYTES:
                        return None
                return bytes(content)
        except requests.RequestException as exc:
            # Do not make every picture on the map wait for its own timeout.
            self._failed[name] = self._clock() + RETRY_SECONDS
            logger.warning("Map pictures (%s) are unavailable: %s", name, type(exc).__name__)
            return None

    def wind(self) -> list[dict]:
        with self._wind_lock:
            now = self._clock()
            if self._wind and now - self._wind[0] < WIND_SECONDS:
                return self._wind[1]
            if now < self._failed.get("wind", 0):
                raise MapUnavailable("wind")
            try:
                points = self._fetch_wind()
            except (requests.RequestException, KeyError, TypeError, ValueError) as exc:
                self._failed["wind"] = now + RETRY_SECONDS
                logger.warning("Wind flow is unavailable: %s", type(exc).__name__)
                raise MapUnavailable("wind") from exc
            self._wind = (now, points)
            return points

    def _fetch_wind(self) -> list[dict]:
        grid = [(lat, lon) for lat in range(8, 15) for lon in range(-65, -56)]
        response = self._get(
            settings.OPEN_METEO_BASE_URL,
            params=with_key(
                {
                    "latitude": ",".join(str(lat) for lat, _ in grid),
                    "longitude": ",".join(str(lon) for _, lon in grid),
                    "current": "wind_speed_10m,wind_direction_10m",
                    "wind_speed_unit": "kmh",
                }
            ),
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        points = [
            {
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "speed_kmh": float(place["current"]["wind_speed_10m"]),
                "from_degrees": float(place["current"]["wind_direction_10m"]),
            }
            for place in response.json()
            if place["current"]["wind_speed_10m"] is not None
            and place["current"]["wind_direction_10m"] is not None
        ]
        if not points:
            raise ValueError("no wind")
        return points
