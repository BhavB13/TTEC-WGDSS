"""One retraining run: refresh weather history, train, compare, promote."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from sqlalchemy import func, select

from app.forecasting.dataset import Frame, load_frame
from app.forecasting.registry import VERSION_FORMAT, ModelRegistry, NoModel
from app.forecasting.training import challenge, choose_weights, train
from app.forecasting.weather import DAY1, WeatherStore, WeatherUnavailable, fetch_day_ahead
from app.models.telemetry import TelemetryHourly
from app.telemetry.clock import hour_floor, utc_now
from app.telemetry.fields import DEMAND
from app.telemetry.store import SIMULATOR_SOURCE, TelemetryStore

logger = logging.getLogger(__name__)

# Older years teach less about today's load and cost training time.
MAX_HISTORY = timedelta(days=800)


def training_frame(telemetry: TelemetryStore, weather: WeatherStore, now: datetime) -> Frame:
    with telemetry.session_factory() as session:
        first, last = session.execute(
            select(func.min(TelemetryHourly.hour_start), func.max(TelemetryHourly.hour_start)).where(
                TelemetryHourly.field == DEMAND,
                TelemetryHourly.value.is_not(None),
                TelemetryHourly.hour_start < hour_floor(now),
            )
        ).one()
    if first is None:
        raise NoModel("There is no demand history to train on")
    end = last + timedelta(hours=1)
    return load_frame(
        max(first, end - MAX_HISTORY), end, telemetry=telemetry, weather=weather, lead=DAY1
    )


def update_weather_history(
    weather: WeatherStore, start: datetime, end: datetime, fetch=fetch_day_ahead
) -> None:
    """Download day-ahead forecasts not stored yet, a few months at a time."""

    stored = weather.covered_through(DAY1)
    begin = start.date() if stored is None else max(start.date(), stored.date() - timedelta(days=2))
    while begin <= end.date():
        finish = min(begin + timedelta(days=92), end.date())
        weather.save(fetch(begin, finish))
        begin = finish + timedelta(days=1)


def retrain(
    telemetry: TelemetryStore,
    weather: WeatherStore,
    registry: ModelRegistry,
    now: datetime | None = None,
    *,
    fetch=fetch_day_ahead,
) -> dict[str, object]:
    now = now or utc_now()
    frame = training_frame(telemetry, weather, now)
    try:
        update_weather_history(weather, frame.start, frame.hour(len(frame) - 1), fetch)
        frame = training_frame(telemetry, weather, now)
    except WeatherUnavailable:
        logger.warning("Training continues with the weather already stored")
    frame.weights, weight_evidence = choose_weights(frame)
    simulated = telemetry.collected_source() == SIMULATOR_SOURCE
    try:
        active = registry.active()
    except NoModel:
        active = None
    if active is not None and active.simulated != simulated:
        active = None  # not a fair or safe comparison
    comparison = challenge(frame, active) if active is not None else None
    bundle = train(frame, now.strftime(VERSION_FORMAT))
    bundle.simulated = simulated
    bundle.notes = {"weights": weight_evidence, "comparison": comparison}
    registry.save(bundle)
    promoted = comparison is None or bool(comparison["promote"])
    if promoted:
        registry.activate(bundle.version)
    registry.prune()
    return {"version": bundle.version, "promoted": promoted, **bundle.notes}
