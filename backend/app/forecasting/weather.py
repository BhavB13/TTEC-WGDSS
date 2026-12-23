"""Point weather from two independent forecast models.

Averaging ECMWF and GFS beat either one alone in validation. Training uses
forecasts issued a day ahead, never weather observed afterwards.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, timedelta

import numpy as np
import requests
from sqlalchemy import select

from app.core.config import settings
from app.data.temperature_sampling import TRINIDAD_TEMPERATURE_SAMPLING_POINTS as POINTS
from app.database.session import SessionLocal
from app.models.forecasting import PointWeather
from app.telemetry.clock import utc_now

MODELS = ("ecmwf_ifs025", "gfs_seamless")
VARIABLES = {
    "temperature_2m": "temperature_c",
    "relative_humidity_2m": "humidity_percent",
    "cloud_cover": "cloud_percent",
    "precipitation": "rain_mm",
    "shortwave_radiation": "sunshine_wm2",
}
COLUMNS = tuple(VARIABLES.values())
DAY1, LATEST = "day1", "latest"
# Enough past days for "warmer than the last week" comparisons.
PAST_DAYS = 14
# An older download is ignored, so a failed source cannot linger in the average.
MAX_DOWNLOAD_AGE = timedelta(hours=12)


class WeatherUnavailable(RuntimeError):
    pass


def hand_set_weights() -> dict[str, float]:
    total = sum(point.demand_weight for point in POINTS)
    return {point.id: point.demand_weight / total for point in POINTS}


def fetch_day_ahead(start: date, end: date, get: Callable = requests.get) -> list[dict]:
    """Forecasts issued about 24 hours before each hour in ``[start, end]``."""

    return _fetch(
        settings.OPEN_METEO_PREVIOUS_RUNS_URL,
        {"start_date": start.isoformat(), "end_date": end.isoformat()},
        "_previous_day1",
        DAY1,
        get,
    )


def fetch_latest(get: Callable = requests.get) -> list[dict]:
    return _fetch(
        settings.OPEN_METEO_BASE_URL,
        {"past_days": str(PAST_DAYS), "forecast_days": "3"},
        "",
        LATEST,
        get,
    )


def with_key(params: dict[str, str]) -> dict[str, str]:
    key = settings.OPEN_METEO_API_KEY
    return {**params, "apikey": key} if key else params


def _fetch(url: str, period: dict[str, str], suffix: str, lead: str, get: Callable) -> list[dict]:
    rows: list[dict] = []
    problems = 0
    for model in MODELS:
        params = {
            "latitude": ",".join(str(point.latitude) for point in POINTS),
            "longitude": ",".join(str(point.longitude) for point in POINTS),
            "hourly": ",".join(name + suffix for name in VARIABLES),
            "models": model,
            "timezone": "GMT",
            **period,
        }
        try:
            response = get(url, params=with_key(params), timeout=30)
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, list) or len(payload) != len(POINTS):
                raise ValueError("unexpected number of points")
            for point, place in zip(POINTS, payload, strict=True):
                hourly = place["hourly"]
                series = [hourly[name + suffix] for name in VARIABLES]
                for index, text in enumerate(hourly["time"]):
                    rows.append(
                        {
                            "point_id": point.id,
                            "model": model,
                            "lead": lead,
                            "valid_hour": datetime.fromisoformat(text),
                            **{
                                column: values[index]
                                for column, values in zip(COLUMNS, series, strict=True)
                            },
                        }
                    )
        except (requests.RequestException, KeyError, TypeError, ValueError, IndexError):
            # One model is still useful. The address may hold a key, so the
            # original error is not repeated.
            problems += 1
    if problems == len(MODELS):
        raise WeatherUnavailable("Weather forecasts could not be downloaded")
    return rows


class WeatherStore:
    def __init__(self, session_factory=SessionLocal) -> None:
        self.session_factory = session_factory

    def save(self, rows: list[dict], now: datetime | None = None) -> int:
        if not rows:
            return 0
        now = now or utc_now()
        hours = [row["valid_hour"] for row in rows]
        with self.session_factory.begin() as session:
            existing = {
                (row.lead, row.valid_hour, row.model, row.point_id): row
                for row in session.scalars(
                    select(PointWeather).where(
                        PointWeather.lead.in_({row["lead"] for row in rows}),
                        PointWeather.valid_hour.between(min(hours), max(hours)),
                    )
                )
            }
            for row in rows:
                key = (row["lead"], row["valid_hour"], row["model"], row["point_id"])
                if key in existing:
                    for column in COLUMNS:
                        setattr(existing[key], column, row[column])
                    existing[key].downloaded_at = now
                else:
                    session.add(PointWeather(**row, downloaded_at=now))
        return len(rows)

    def covered_through(self, lead: str) -> datetime | None:
        with self.session_factory() as session:
            return session.scalar(
                select(PointWeather.valid_hour)
                .where(PointWeather.lead == lead)
                .order_by(PointWeather.valid_hour.desc())
                .limit(1)
            )

    def grid(
        self, lead: str, start: datetime, hours: int, since: datetime | None = None
    ) -> dict[str, np.ndarray]:
        """``{column: array[point, hour]}``, averaged over the weather models.

        Rows last downloaded before ``since`` are ignored.
        """

        total = {name: np.zeros((len(POINTS), hours)) for name in COLUMNS}
        count = {name: np.zeros((len(POINTS), hours)) for name in COLUMNS}
        position = {point.id: index for index, point in enumerate(POINTS)}
        with self.session_factory() as session:
            for row in session.execute(
                select(
                    PointWeather.point_id,
                    PointWeather.valid_hour,
                    *(getattr(PointWeather, name) for name in COLUMNS),
                ).where(
                    PointWeather.lead == lead,
                    PointWeather.valid_hour >= start,
                    PointWeather.valid_hour < start + timedelta(hours=hours),
                    PointWeather.downloaded_at >= (since or datetime.min),
                )
            ):
                place = position.get(row[0])
                if place is None:
                    continue
                hour = int((row[1] - start).total_seconds() // 3600)
                for name, value in zip(COLUMNS, row[2:], strict=True):
                    if value is not None:
                        total[name][place, hour] += value
                        count[name][place, hour] += 1
        return {
            name: np.divide(
                total[name], count[name], out=np.full_like(total[name], np.nan), where=count[name] > 0
            )
            for name in COLUMNS
        }
