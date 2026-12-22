from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.data.temperature_sampling import TRINIDAD_TEMPERATURE_SAMPLING_POINTS as POINTS
from app.forecasting.registry import NoModel
from app.forecasting.runner import forecast_health, registry
from app.forecasting.service import ForecastService, capacity_risk, next_peak
from app.forecasting.training import NO_WEATHER, WEATHER
from app.telemetry.clock import hour_floor, to_local, utc_now
from app.telemetry.fields import ONLINE
from app.telemetry.state import DataState, telemetry_state
from app.telemetry.store import TelemetryStore

router = APIRouter(prefix="/forecast")

# A forecast is issued every hour. Older than this means issuing has stopped.
MAX_AGE = timedelta(hours=2)


class ForecastHour(BaseModel):
    hour: datetime
    hours_ahead: int
    expected_mw: float
    lower_mw: float
    upper_mw: float
    # Empty unless SCADA is supplying current capacity.
    margin_mw: float | None = None
    chance_short_percent: float | None = None
    risk: str | None = None


class DemandForecast(BaseModel):
    available: bool
    reason: str | None
    simulated: bool
    issued_at: datetime | None = None
    demand_known_through: datetime | None = None
    weather_used: bool | None = None
    model_version: str | None = None
    next_peak: ForecastHour | None = None
    highest_risk: ForecastHour | None = None
    risk_reason: str | None = None
    hours: list[ForecastHour] = []


class AccuracyRow(BaseModel):
    horizon_hours: int
    forecasts: int
    mean_error_mw: float
    inside_range_percent: float


class PointWeight(BaseModel):
    id: str
    name: str
    weight_percent: float


class ModelStatus(BaseModel):
    available: bool
    reason: str | None
    version: str | None = None
    trained_from: datetime | None = None
    trained_through: datetime | None = None
    uses_weather: bool | None = None
    # Error on past weeks the model had not seen, by hours ahead.
    tested_error_mw: dict[int, float] = {}
    last_week_error_mw: dict[int, float] = {}
    point_weights: list[PointWeight] = []
    weight_source: str | None = None
    weight_reason: str | None = None
    weather_updated_at: datetime | None = None
    weather_problem: str | None = None
    training_now: bool = False
    training_problem: str | None = None


def _forecast() -> DemandForecast:
    store, now = TelemetryStore(), utc_now()
    state = telemetry_state(store, now)
    stored = ForecastService(telemetry=store, registry=registry).latest()
    health = forecast_health()
    if stored is None or now - stored[0].issue_hour > MAX_AGE:
        return DemandForecast(
            available=False,
            reason=health.forecast_problem or "No current forecast has been issued",
            simulated=state.simulated,
        )
    forecast, created = stored
    risks, risk_reason = {}, None
    online = state.fields[ONLINE]
    if state.state is DataState.REPLAY or online.state is DataState.REPLAY:
        risk_reason = "Risk needs current capacity readings from SCADA"
    else:
        try:
            risks = {
                item.target_hour: item for item in capacity_risk(forecast, registry, online.value)
            }
        except NoModel as exc:
            risk_reason = str(exc)
    hours = {}
    for point in forecast.points:
        risk = risks.get(point.target_hour)
        hours[point.target_hour] = ForecastHour(
            hour=to_local(point.target_hour),
            hours_ahead=point.horizon_hours,
            expected_mw=point.expected_mw,
            lower_mw=point.lower_mw,
            upper_mw=point.upper_mw,
            margin_mw=risk.margin_mw if risk else None,
            chance_short_percent=risk.chance_short_percent if risk else None,
            risk=risk.level if risk else None,
        )
    return DemandForecast(
        available=True,
        reason=health.forecast_problem,
        simulated=state.simulated,
        issued_at=to_local(created),
        demand_known_through=to_local(forecast.data_through),
        weather_used=forecast.weather_used,
        model_version=forecast.model_version,
        next_peak=hours[next_peak(forecast).target_hour],
        highest_risk=(
            max(hours.values(), key=lambda item: item.chance_short_percent) if risks else None
        ),
        risk_reason=risk_reason,
        hours=list(hours.values()),
    )


def _model() -> ModelStatus:
    health = forecast_health()
    common = {
        "weather_updated_at": (
            to_local(health.weather_updated_at) if health.weather_updated_at else None
        ),
        "weather_problem": health.weather_problem,
        "training_now": health.training_now,
        "training_problem": health.training_problem,
    }
    try:
        bundle = registry.active()
    except NoModel as exc:
        return ModelStatus(available=False, reason=str(exc), **common)
    variant = WEATHER if (WEATHER, 1) in bundle.fits else NO_WEATHER
    # Normally the newest complete hour is one behind, so h ahead has a gap of h + 1.
    fits = {
        gap - 1: fit for (name, gap), fit in bundle.fits.items() if name == variant and 2 <= gap <= 25
    }
    weights = bundle.notes.get("weights") or {}
    return ModelStatus(
        available=True,
        reason=None,
        version=bundle.version,
        trained_from=to_local(bundle.trained_from),
        trained_through=to_local(bundle.trained_through),
        uses_weather=variant == WEATHER,
        tested_error_mw={
            ahead: round(fit.metrics["model" if fit.method == "model" else "simple_rule"], 1)
            for ahead, fit in fits.items()
        },
        last_week_error_mw={ahead: round(fit.metrics["last_week"], 1) for ahead, fit in fits.items()},
        point_weights=[
            PointWeight(
                id=point.id, name=point.name, weight_percent=round(100 * bundle.weights[point.id], 1)
            )
            for point in POINTS
        ],
        weight_source=weights.get("source"),
        weight_reason=weights.get("reason"),
        **common,
    )


@router.get("", response_model=DemandForecast)
async def get_forecast() -> DemandForecast:
    """This hour and the next 24, with an 80% range."""

    return await asyncio.to_thread(_forecast)


@router.get("/accuracy", response_model=list[AccuracyRow])
async def get_accuracy(days: int = Query(7, ge=1, le=90)) -> list[AccuracyRow]:
    """How issued forecasts compared with what happened."""

    end = hour_floor(utc_now())
    rows = await asyncio.to_thread(
        ForecastService(registry=registry).accuracy, end - timedelta(days=days), end
    )
    return [AccuracyRow(**row) for row in rows]


@router.get("/model", response_model=ModelStatus)
async def get_model() -> ModelStatus:
    try:
        return await asyncio.to_thread(_model)
    except KeyError:
        raise HTTPException(500, "The active forecast model is incomplete") from None
