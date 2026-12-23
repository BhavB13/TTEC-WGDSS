from __future__ import annotations

import asyncio
from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.access.guard import COOKIE, Engineer, while_signed_in
from app.forecasting.runner import registry
from app.operations.history import day_record, stored_days
from app.operations.overview import ActionView, Overview, build_overview, picture
from app.operations.overview import _action_views as action_views
from app.operations.plan import (
    Action,
    InvalidPlan,
    PlanChanged,
    PlanStore,
    actions_of,
    accept,
    evaluate,
)
from app.operations.stream import LiveHub
from app.telemetry.clock import TRINIDAD_TZ, to_local, to_utc_naive, utc_now
from app.telemetry.store import TelemetryStore

router = APIRouter()


def _overview() -> Overview:
    return build_overview(TelemetryStore(), registry)


hub = LiveHub(_overview)


class ActionInput(BaseModel):
    block_id: str = Field(min_length=1, max_length=100)
    units: int = Field(ge=1, le=100)
    start_at: datetime = Field(description="Times without an offset are Trinidad time")

    def action(self) -> Action:
        return Action(self.block_id, self.units, to_utc_naive(self.start_at, TRINIDAD_TZ))


class PlanTest(BaseModel):
    actions: list[ActionInput] = Field(max_length=20)
    replaces: int = Field(0, ge=0, description="The plan version this one is based on")


class PlanSave(PlanTest):
    replaces: int = Field(ge=0, description="The plan version this one is based on")
    note: str = Field(default="", max_length=300)


class PlanTestHour(BaseModel):
    hour: datetime
    capacity_mw: float
    margin_mw: float
    chance_short_percent: float
    risk: str


class PlanTestResult(BaseModel):
    # From the WGDSS simulator, not from T&TEC.
    simulated: bool
    actions: list[ActionView]
    hours: list[PlanTestHour]
    highest_chance_percent: float
    short_by_mw: float
    problems: list[str]


class Saved(BaseModel):
    version: int


class StoredDay(BaseModel):
    day: date
    hours: int


class Point(BaseModel):
    at: datetime
    value: float


class DayField(BaseModel):
    detail: str
    points: list[Point]
    highest: Point


class DayForecastHour(BaseModel):
    at: datetime
    expected_mw: float
    lower_mw: float
    upper_mw: float


class DayForecast(BaseModel):
    made_at: datetime
    weather_used: bool
    hours: list[DayForecastHour]


class DayPlanAction(BaseModel):
    block_id: str
    units: int
    start_at: datetime


class DayPlan(BaseModel):
    saved_at: datetime
    author: str
    note: str
    actions: list[DayPlanAction]


class DayRecord(BaseModel):
    day: date
    fields: dict[str, DayField]
    hourly_demand: list[Point]
    forecasts: list[DayForecast]
    plans: list[DayPlan]


@router.get("/live", response_model=Overview)
async def get_live() -> Overview:
    """The current picture. Screens normally use /live/stream instead."""

    return await asyncio.to_thread(_overview)


@router.get("/live/stream", response_class=StreamingResponse)
async def stream_live(request: Request) -> StreamingResponse:
    """Server-sent events: overview, problem, beat and signed_out."""

    return StreamingResponse(
        while_signed_in(hub.subscribe(), request.cookies.get(COOKIE, "")),
        media_type="text/event-stream",
        headers={"X-Accel-Buffering": "no"},
    )


@router.post("/plan/test", response_model=PlanTestResult)
async def test_plan(request: PlanTest) -> PlanTestResult:
    """Work out what a plan would do, without saving it."""

    return await asyncio.to_thread(_test, request)


def _test(request: PlanTest) -> PlanTestResult:
    seen = picture(TelemetryStore(), registry)
    actions = _accept(request, PlanStore(), seen.now)
    if seen.situation is None:
        raise HTTPException(409, seen.risk_reason or "Current readings are needed to test a plan")
    result = evaluate(seen.situation, actions)
    return PlanTestResult(
        simulated=seen.state.simulated,
        actions=action_views(result, actions),
        hours=[
            PlanTestHour(
                hour=to_local(hour.target_hour),
                capacity_mw=hour.capacity_mw,
                margin_mw=hour.margin_mw,
                chance_short_percent=hour.chance_short_percent,
                risk=hour.level,
            )
            for hour in result.hours
        ],
        highest_chance_percent=result.highest_chance_percent,
        short_by_mw=result.short_by_mw,
        problems=list(result.problems),
    )


@router.post("/plan", response_model=Saved)
async def save_plan(request: PlanSave, person: Engineer) -> Saved:
    """Share a plan with every screen. This never sends anything to SCADA."""

    saved = await asyncio.to_thread(_save, request, person.name)
    hub.nudge()
    return saved


def _accept(request: PlanTest, store: PlanStore, now: datetime) -> list[Action]:
    current = store.current()
    shared = actions_of(current) if current and current.id == request.replaces else []
    try:
        return accept([item.action() for item in request.actions], now, shared)
    except InvalidPlan as exc:
        raise HTTPException(422, str(exc)) from exc


def _save(request: PlanSave, author: str) -> Saved:
    now, store = utc_now(), PlanStore()
    actions = _accept(request, store, now)
    try:
        plan = store.save(request.replaces, actions, author, request.note, now)
    except PlanChanged as exc:
        raise HTTPException(409, str(exc)) from exc
    return Saved(version=plan.id)


@router.get("/history/days", response_model=list[StoredDay])
async def get_days() -> list[StoredDay]:
    days = await asyncio.to_thread(stored_days, TelemetryStore())
    return [StoredDay(day=day, hours=hours) for day, hours in days.items()]


@router.get("/history/days/{day}", response_model=DayRecord)
async def get_day(
    day: Annotated[date, Path(ge=date(2000, 1, 1), le=date(2100, 1, 1))],
) -> DayRecord:
    """One day's readings with the forecasts and plans made during it."""

    record = await asyncio.to_thread(day_record, TelemetryStore(), day)
    if record is None:
        raise HTTPException(404, "WGDSS has no readings for that day")
    return DayRecord(**record)
