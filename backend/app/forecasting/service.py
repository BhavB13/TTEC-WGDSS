"""Issue, store and score demand forecasts."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import numpy as np
from sqlalchemy import select

from app.core.config import settings
from app.forecasting.dataset import HOUR, load_frame
from app.forecasting.features import HISTORY_HOURS
from app.forecasting.registry import ModelRegistry
from app.forecasting.training import (
    HORIZON_HOURS,
    MAX_DELAY_HOURS,
    NO_WEATHER,
    WEATHER,
)
from app.forecasting.weather import LATEST, WeatherStore
from app.models.forecasting import LoadForecastPoint, LoadForecastRun
from app.telemetry.clock import hour_floor, utc_now
from app.telemetry.fields import DEMAND
from app.telemetry.store import TelemetryStore

LOWER, UPPER = 0.10, 0.90  # an 80% range


class ForecastUnavailable(RuntimeError):
    """The message is written for control engineers."""


@dataclass(frozen=True)
class ForecastPoint:
    target_hour: datetime
    horizon_hours: int
    gap: int
    expected_mw: float
    lower_mw: float
    upper_mw: float
    spread_mw: float


@dataclass(frozen=True)
class Forecast:
    issue_hour: datetime
    data_through: datetime
    model_version: str
    weather_used: bool
    points: tuple[ForecastPoint, ...]


class ForecastService:
    def __init__(
        self,
        telemetry: TelemetryStore | None = None,
        weather: WeatherStore | None = None,
        registry: ModelRegistry | None = None,
    ) -> None:
        self.telemetry = telemetry or TelemetryStore()
        self.weather = weather or WeatherStore(self.telemetry.session_factory)
        self.registry = registry or ModelRegistry()

    def forecast(
        self, now: datetime | None = None, *, lead: str = LATEST, as_known_then: bool = False
    ) -> Forecast:
        """Forecast this hour and the next 24.

        ``as_known_then`` hides readings that had not arrived by ``now``. Use it
        when recreating a past forecast.
        """

        now = now or utc_now()
        bundle = self.registry.active()
        issue = hour_floor(now)
        frame = load_frame(
            issue - HISTORY_HOURS * HOUR,
            issue + (HORIZON_HOURS + 1) * HOUR,
            telemetry=self.telemetry,
            weather=self.weather,
            lead=lead,
            known_by=now if as_known_then else None,
            weights=bundle.weights,
        )
        first = frame.index(issue)
        frame.demand[first:] = np.nan
        frame.temperature[first:] = np.nan
        known = np.flatnonzero(np.isfinite(frame.demand))
        if not len(known) or first - 1 - known[-1] > MAX_DELAY_HOURS:
            raise ForecastUnavailable(
                f"Demand readings are more than {MAX_DELAY_HOURS} hours behind"
            )
        newest = int(known[-1])
        targets = range(first, first + HORIZON_HOURS + 1)
        weather_used = (WEATHER, 1) in bundle.fits and bool(
            frame.has_weather[first - 24 * 8 :].all()
        )
        variant = WEATHER if weather_used else NO_WEATHER
        points = []
        for target in targets:
            gap = target - newest
            rows = np.zeros(len(frame), bool)
            rows[target] = True
            expected = float(bundle.predict(frame, gap, rows, with_weather=weather_used)[0])
            if not np.isfinite(expected):
                raise ForecastUnavailable("Too little recent demand history to forecast")
            error = bundle.fits[variant, gap].uncertainty
            spread = float(error.spread[frame.hour_of_day[target]])
            points.append(
                ForecastPoint(
                    target_hour=frame.hour(target),
                    horizon_hours=target - first,
                    gap=gap,
                    expected_mw=round(expected, 1),
                    lower_mw=round(error.value(expected, spread, LOWER), 1),
                    upper_mw=round(error.value(expected, spread, UPPER), 1),
                    spread_mw=round(spread, 2),
                )
            )
        return Forecast(
            issue_hour=issue,
            data_through=frame.hour(newest) + HOUR,
            model_version=bundle.version,
            weather_used=weather_used,
            points=tuple(points),
        )

    def save(self, forecast: Forecast, now: datetime | None = None) -> bool:
        """Store a forecast once. Returns False when it was already stored."""

        same = (
            LoadForecastRun.issue_hour == forecast.issue_hour,
            LoadForecastRun.data_through == forecast.data_through,
            LoadForecastRun.model_version == forecast.model_version,
            LoadForecastRun.weather_used == forecast.weather_used,
        )
        with self.telemetry.session_factory.begin() as session:
            if session.scalar(select(LoadForecastRun.id).where(*same).limit(1)) is not None:
                return False
            session.add(
                LoadForecastRun(
                    issue_hour=forecast.issue_hour,
                    created_at=now or utc_now(),
                    data_through=forecast.data_through,
                    model_version=forecast.model_version,
                    weather_used=forecast.weather_used,
                    points=[
                        LoadForecastPoint(
                            target_hour=item.target_hour,
                            horizon_hours=item.horizon_hours,
                            expected_mw=item.expected_mw,
                            lower_mw=item.lower_mw,
                            upper_mw=item.upper_mw,
                            spread_mw=item.spread_mw,
                        )
                        for item in forecast.points
                    ],
                )
            )
        return True

    def latest(self) -> tuple[Forecast, datetime] | None:
        """The newest stored forecast and when it was made."""

        with self.telemetry.session_factory() as session:
            run = session.scalar(
                select(LoadForecastRun).order_by(LoadForecastRun.id.desc()).limit(1)
            )
            if run is None:
                return None
            newest = run.data_through - HOUR
            return (
                Forecast(
                    issue_hour=run.issue_hour,
                    data_through=run.data_through,
                    model_version=run.model_version,
                    weather_used=run.weather_used,
                    points=tuple(
                        ForecastPoint(
                            target_hour=item.target_hour,
                            horizon_hours=item.horizon_hours,
                            gap=int((item.target_hour - newest) / HOUR),
                            expected_mw=item.expected_mw,
                            lower_mw=item.lower_mw,
                            upper_mw=item.upper_mw,
                            spread_mw=item.spread_mw,
                        )
                        for item in run.points
                    ),
                ),
                run.created_at,
            )

    def accuracy(self, start: datetime, end: datetime) -> list[dict[str, float]]:
        """Stored forecasts against what happened, by hours ahead."""

        actual = {
            row.hour_start: row.value
            for row in self.telemetry.hourly(DEMAND, start, end)
            if row.value is not None
        }
        errors: dict[int, list[tuple[float, bool]]] = {}
        with self.telemetry.session_factory() as session:
            for point in session.scalars(
                select(LoadForecastPoint).where(
                    LoadForecastPoint.target_hour >= start, LoadForecastPoint.target_hour < end
                )
            ):
                value = actual.get(point.target_hour)
                if value is not None:
                    errors.setdefault(point.horizon_hours, []).append(
                        (abs(value - point.expected_mw), point.lower_mw <= value <= point.upper_mw)
                    )
        return [
            {
                "horizon_hours": horizon,
                "forecasts": len(items),
                "mean_error_mw": round(float(np.mean([error for error, _ in items])), 1),
                "inside_range_percent": round(100 * float(np.mean([hit for _, hit in items])), 1),
            }
            for horizon, items in sorted(errors.items())
        ]


# -- capacity risk ---------------------------------------------------------


@dataclass(frozen=True)
class HourRisk:
    target_hour: datetime
    # Capacity left after expected demand and the reserve target.
    margin_mw: float
    chance_short_percent: float
    level: str


def capacity_risk(
    forecast: Forecast, registry: ModelRegistry, online_mw: float, reserve_mw: float | None = None
) -> list[HourRisk]:
    """Chance that demand eats into the reserve, if online capacity stays as it is."""

    reserve = settings.CAPACITY_RISK_REQUIRED_RESERVE_MW if reserve_mw is None else reserve_mw
    bundle = registry.get(forecast.model_version)
    variant = WEATHER if forecast.weather_used else NO_WEATHER
    result = []
    for point in forecast.points:
        chance = bundle.fits[variant, point.gap].uncertainty.chance_above(
            point.expected_mw, point.spread_mw, online_mw - reserve
        )
        result.append(
            HourRisk(
                target_hour=point.target_hour,
                margin_mw=round(online_mw - reserve - point.expected_mw, 1),
                chance_short_percent=round(100 * chance, 1),
                level=risk_level(chance),
            )
        )
    return result


def risk_level(chance: float) -> str:
    for level, threshold in (
        ("ACT", settings.CAPACITY_RISK_ADD_GENERATION_PROBABILITY_THRESHOLD),
        ("PREPARE", settings.CAPACITY_RISK_PREPARE_PROBABILITY_THRESHOLD),
        ("WATCH", settings.CAPACITY_RISK_WATCH_PROBABILITY_THRESHOLD),
    ):
        if chance >= threshold:
            return level
    return "NORMAL"


def next_peak(forecast: Forecast) -> ForecastPoint:
    ahead = [point for point in forecast.points if point.horizon_hours >= 1]
    return max(ahead, key=lambda point: point.expected_mw)
