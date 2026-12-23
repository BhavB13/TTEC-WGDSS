"""The single live picture sent to every screen."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from math import ceil

from pydantic import BaseModel

from app.core.config import settings
from app.forecasting.registry import ModelRegistry, NoModel
from app.forecasting.runner import forecast_health
from app.forecasting.service import Forecast, ForecastService
from app.forecasting.training import NO_WEATHER, WEATHER
from app.operations.history import replay_day
from app.operations.plan import (
    Action,
    Evaluation,
    PlanStore,
    Situation,
    actions_of,
    blocks,
    evaluate,
    still_relevant,
    first_helped,
    suggest,
)
from app.telemetry.clock import to_local, utc_now
from app.telemetry.collector import collector_health
from app.telemetry.fields import AVAILABLE, DEMAND, ONLINE
from app.telemetry.state import DataState, TelemetryState, telemetry_state
from app.telemetry.store import TelemetryStore

# A forecast is issued every hour. Older than this means issuing has stopped.
MAX_FORECAST_AGE = timedelta(hours=2)


class FieldView(BaseModel):
    value: float | None
    observed_at: datetime | None
    state: str
    held_back: list[str]


class HourView(BaseModel):
    hour: datetime
    hours_ahead: int
    expected_mw: float
    lower_mw: float
    upper_mw: float
    # Without any plan, and with the shared plan. Empty when capacity is unknown.
    margin_mw: float | None = None
    chance_short_percent: float | None = None
    risk: str | None = None
    planned_capacity_mw: float | None = None
    planned_margin_mw: float | None = None
    planned_chance_short_percent: float | None = None
    planned_risk: str | None = None


class ForecastView(BaseModel):
    available: bool
    reason: str | None
    made_at: datetime | None = None
    demand_known_through: datetime | None = None
    weather_used: bool | None = None
    model_version: str | None = None
    peak: HourView | None = None
    hours: list[HourView] = []


class ActionView(BaseModel):
    block_id: str
    label: str
    units: int
    total_mw: float
    start_at: datetime
    online_at: datetime
    status: str
    counted: bool


class PlanView(BaseModel):
    version: int
    saved_at: datetime | None
    author: str | None
    note: str
    actions: list[ActionView]
    problems: list[str]
    highest_chance_percent: float | None
    short_by_mw: float | None


class SuggestionView(BaseModel):
    available: bool
    # Why there is no suggestion, in words an engineer can act on.
    reason: str | None
    needed: bool = False
    actions: list[ActionView] = []
    highest_chance_before_percent: float | None = None
    highest_chance_after_percent: float | None = None
    short_by_mw: float = 0


class BlockView(BaseModel):
    id: str
    label: str
    unit_mw: float
    available_units: int
    lead_minutes: int
    confirmed: bool


class Overview(BaseModel):
    state: str
    reason: str
    simulated: bool
    fields: dict[str, FieldView]
    reserve_target_mw: float
    rules_confirmed: bool
    # When the capacity behind the risk figures was read.
    risk_as_of: datetime | None
    risk_reason: str | None
    # The first hour a new start could still cover. The highest chances below count
    # only hours from here on, because no plan can change the ones before.
    helped_from: datetime | None
    # Risky hours before that: if nothing starts, and even with the shared plan.
    early_risk_hours: list[datetime]
    too_late_hours: list[datetime]
    forecast: ForecastView
    plan: PlanView
    suggestion: SuggestionView
    blocks: list[BlockView]
    # An earlier day to look at while SCADA is down. Never mixed into the above.
    replay_day: date | None
    scada_problem: str | None
    weather_problem: str | None


@dataclass
class Picture:
    """Inputs gathered once and shared by the overview and plan checks."""

    now: datetime
    state: TelemetryState
    forecast: Forecast | None
    made_at: datetime | None
    situation: Situation | None
    risk_reason: str | None


def picture(store: TelemetryStore, registry: ModelRegistry, now: datetime | None = None) -> Picture:
    now = now or utc_now()
    state = telemetry_state(store, now)
    stored = ForecastService(telemetry=store, registry=registry).latest()
    if stored is None or not timedelta(0) <= now - stored[0].issue_hour <= MAX_FORECAST_AGE:
        reason = forecast_health().forecast_problem or "No current forecast"
        return Picture(now, state, None, None, None, reason)
    forecast, made_at = stored
    online, available = state.fields[ONLINE], state.fields[AVAILABLE]
    if state.state is DataState.REPLAY or online.state is DataState.REPLAY:
        # Old capacity must never lead to advice.
        reason = "Risk needs current demand and capacity readings from SCADA"
        return Picture(now, state, forecast, made_at, None, reason)
    if online.held_back or available.held_back or state.fields[DEMAND].held_back:
        # A rejected reading may be the first sign of a trip.
        reason = "Risk is paused while a new demand or capacity reading is confirmed"
        return Picture(now, state, forecast, made_at, None, reason)
    try:
        bundle = registry.get(forecast.model_version)
        if bundle.simulated != state.simulated:
            raise NoModel
        variant = WEATHER if forecast.weather_used else NO_WEATHER
        uncertainty = {p.gap: bundle.fits[variant, p.gap].uncertainty for p in forecast.points}
    except (NoModel, KeyError):
        return Picture(now, state, forecast, made_at, None, "No forecast model fits these readings yet")
    # Hours that have already ended no longer matter.
    current = tuple(p for p in forecast.points if p.target_hour + timedelta(hours=1) > now)
    situation = Situation(
        now=now,
        forecast=Forecast(
            forecast.issue_hour,
            forecast.data_through,
            forecast.model_version,
            forecast.weather_used,
            current,
        ),
        uncertainty=uncertainty,
        online_mw=online.value,
        online_observed_at=online.observed_at,
        available_mw=available.value if available.state is not DataState.REPLAY else None,
        reserve_mw=settings.CAPACITY_RISK_REQUIRED_RESERVE_MW,
    )
    return Picture(now, state, forecast, made_at, situation, None)


def build_overview(
    store: TelemetryStore, registry: ModelRegistry, now: datetime | None = None
) -> Overview:
    seen = picture(store, registry, now)
    plans = PlanStore(store.session_factory)
    saved = plans.current()
    actions = still_relevant(actions_of(saved), seen.now)
    before = planned = None
    if seen.situation is not None:
        before, planned = evaluate(seen.situation, []), evaluate(seen.situation, actions)
    down = seen.state.state is DataState.REPLAY
    collector = collector_health()
    return Overview(
        state=seen.state.state,
        reason=seen.state.reason,
        simulated=seen.state.simulated,
        fields={
            name: FieldView(
                value=item.value,
                observed_at=to_local(item.observed_at) if item.observed_at else None,
                state=item.state,
                held_back=list(item.held_back),
            )
            for name, item in seen.state.fields.items()
        },
        reserve_target_mw=settings.CAPACITY_RISK_REQUIRED_RESERVE_MW,
        rules_confirmed=settings.OPERATING_POLICY_STATUS.upper() == "CONFIRMED",
        risk_as_of=to_local(seen.situation.online_observed_at) if seen.situation else None,
        risk_reason=seen.risk_reason,
        helped_from=to_local(first_helped(seen.now)) if before else None,
        early_risk_hours=[to_local(hour) for hour in before.too_late] if before else [],
        too_late_hours=[to_local(hour) for hour in planned.too_late] if planned else [],
        forecast=_forecast_view(seen, before, planned),
        plan=PlanView(
            version=saved.id if saved else 0,
            saved_at=to_local(saved.saved_at) if saved else None,
            author=saved.author if saved else None,
            note=saved.note if saved else "",
            actions=_action_views(planned, actions),
            problems=list(planned.problems) if planned else [],
            highest_chance_percent=planned.highest_chance_percent if planned else None,
            short_by_mw=planned.short_by_mw if planned else None,
        ),
        suggestion=_suggestion_view(seen, before),
        blocks=[BlockView(**vars(block)) for block in blocks()],
        replay_day=replay_day(store, to_local(seen.now).date()) if down else None,
        scada_problem=collector.last_error,
        weather_problem=forecast_health().weather_problem,
    )


def _forecast_view(seen: Picture, before: Evaluation | None, planned: Evaluation | None):
    if seen.forecast is None:
        return ForecastView(available=False, reason=seen.risk_reason)
    by_hour = {} if before is None else {h.target_hour: h for h in before.hours}
    by_plan = {} if planned is None else {h.target_hour: h for h in planned.hours}
    views = {}
    for point in seen.forecast.points:
        if point.target_hour + timedelta(hours=1) <= seen.now:
            continue
        plain, plan = by_hour.get(point.target_hour), by_plan.get(point.target_hour)
        views[point.target_hour] = HourView(
            hour=to_local(point.target_hour),
            hours_ahead=max(0, ceil((point.target_hour - seen.now) / timedelta(hours=1))),
            expected_mw=point.expected_mw,
            lower_mw=point.lower_mw,
            upper_mw=point.upper_mw,
            margin_mw=plain.margin_mw if plain else None,
            chance_short_percent=plain.chance_short_percent if plain else None,
            risk=plain.level if plain else None,
            planned_capacity_mw=plan.capacity_mw if plan else None,
            planned_margin_mw=plan.margin_mw if plan else None,
            planned_chance_short_percent=plan.chance_short_percent if plan else None,
            planned_risk=plan.level if plan else None,
        )
    return ForecastView(
        available=True,
        reason=forecast_health().forecast_problem,
        made_at=to_local(seen.made_at),
        demand_known_through=to_local(seen.forecast.data_through),
        weather_used=seen.forecast.weather_used,
        model_version=seen.forecast.model_version,
        peak=max(
            (item for item in views.values() if item.hours_ahead >= 1),
            key=lambda item: item.expected_mw,
            default=None,
        ),
        hours=list(views.values()),
    )


def _action_views(result: Evaluation | None, actions: list[Action]) -> list[ActionView]:
    if result is not None:
        return [
            ActionView(
                block_id=item.action.block_id,
                label=item.label,
                units=item.action.units,
                total_mw=item.total_mw,
                start_at=to_local(item.action.start_at),
                online_at=to_local(item.online_at),
                status=item.status,
                counted=item.counted,
            )
            for item in result.actions
        ]
    # Without current readings the plan is still listed, but nothing is claimed.
    known = {block.id: block for block in blocks()}
    return [
        ActionView(
            block_id=item.block_id,
            label=known[item.block_id].label,
            units=item.units,
            total_mw=known[item.block_id].unit_mw * item.units,
            start_at=to_local(item.start_at),
            online_at=to_local(
                item.start_at + timedelta(minutes=known[item.block_id].lead_minutes)
            ),
            status="UNKNOWN",
            counted=False,
        )
        for item in actions
        if item.block_id in known
    ]


def _suggestion_view(seen: Picture, before: Evaluation | None) -> SuggestionView:
    if seen.situation is None or before is None:
        return SuggestionView(available=False, reason=seen.risk_reason)
    watch = 100 * settings.CAPACITY_RISK_WATCH_PROBABILITY_THRESHOLD
    if before.highest_chance_percent < watch:
        return SuggestionView(
            available=True,
            reason=None,
            highest_chance_before_percent=before.highest_chance_percent,
            highest_chance_after_percent=before.highest_chance_percent,
        )
    actions = suggest(seen.situation)
    after = evaluate(seen.situation, actions)
    return SuggestionView(
        available=True,
        reason=None if actions else "No start that is set up in WGDSS would help",
        needed=True,
        actions=_action_views(after, actions),
        highest_chance_before_percent=before.highest_chance_percent,
        highest_chance_after_percent=after.highest_chance_percent,
        short_by_mw=after.short_by_mw,
    )
