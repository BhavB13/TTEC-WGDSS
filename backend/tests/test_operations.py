"""The live picture, shared plans, day replay and pushed updates."""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import replace
from datetime import date, datetime, timedelta

import numpy as np
import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import live as api
from app.core.config import settings
from app.forecasting.model import LEVELS, Uncertainty
from app.forecasting.service import Forecast, ForecastPoint, ForecastService
from app.forecasting.training import WEATHER, GapFit
from app.models.base import Base
from app.operations import overview as overview_module
from app.operations import stream
from app.operations.history import day_record, replay_day, stored_days
from app.operations.overview import build_overview
from app.operations.plan import (
    Action,
    InvalidPlan,
    PlanChanged,
    PlanStore,
    Situation,
    actions_of,
    accept,
    evaluate,
    still_relevant,
    suggest,
)
from app.telemetry.client import RawReading
from app.telemetry.fields import AVAILABLE, DEMAND, FIELDS, ONLINE, SPIN, TEMPERATURE, tag_map
from app.telemetry.store import LIVE_SOURCE, SIMULATOR_SOURCE, TelemetryStore

NOW = datetime(2026, 5, 20, 18, 20)  # 2:20 pm in Trinidad
ISSUE = NOW.replace(minute=0)
SMALL = "small-fast-start"
# Errors spread evenly from -2 to +2 times the typical error.
UNCERTAINTY = Uncertainty(np.full(24, 10.0), np.linspace(-2, 2, len(LEVELS)))
VALUES = {DEMAND: 1000.0, TEMPERATURE: 31.0, SPIN: 100.0, AVAILABLE: 1300.0, ONLINE: 1100.0}


def make_forecast(peak_mw=1000.0, peak_hour=4, issue=ISSUE) -> Forecast:
    return Forecast(
        issue,
        issue,
        "20260518T060000Z",
        True,
        tuple(
            ForecastPoint(
                issue + timedelta(hours=h), h, h + 1, mw, mw - 15, mw + 15, 10.0
            )
            for h in range(25)
            for mw in [peak_mw if h == peak_hour else 950.0]
        ),
    )


def make_situation(peak_mw=1000.0, online=1100.0, available=1300.0, peak_hour=4) -> Situation:
    return Situation(
        now=NOW,
        forecast=make_forecast(peak_mw, peak_hour),
        uncertainty={gap: UNCERTAINTY for gap in range(1, 29)},
        online_mw=online,
        online_observed_at=NOW,
        available_mw=available,
        reserve_mw=30.0,
    )


# -- plans -----------------------------------------------------------------


def test_risk_is_the_chance_of_eating_into_the_reserve():
    result = evaluate(make_situation(peak_mw=1070, online=1100), [])
    peak = result.hours[4]
    assert peak.margin_mw == 0
    assert peak.chance_short_percent == pytest.approx(50, abs=0.5)
    assert peak.level == "PREPARE"
    assert result.hours[0].level == "NORMAL"
    # 80% certain needs 60% of the way from the middle to +2 spreads.
    assert result.short_by_mw == pytest.approx(12, abs=0.5)


def test_a_start_counts_only_for_hours_after_it_is_online():
    late = Action(SMALL, 2, ISSUE + timedelta(hours=3, minutes=50))
    in_time = Action(SMALL, 2, ISSUE + timedelta(hours=3, minutes=30))
    situation = make_situation(peak_mw=1080)
    # 20 minutes to start: online at 4:10, after the hour has begun.
    assert evaluate(situation, [late]).hours[4].capacity_mw == 1100
    assert evaluate(situation, [late]).hours[5].capacity_mw == 1130
    result = evaluate(situation, [in_time])
    assert result.hours[3].capacity_mw == 1100
    assert result.hours[4].capacity_mw == 1130
    assert result.hours[4].level == "NORMAL"


def test_capacity_that_should_be_online_is_not_counted_twice():
    result = evaluate(make_situation(), [Action(SMALL, 1, NOW - timedelta(minutes=30))])
    assert result.actions[0].status == "CHECK"
    assert not result.actions[0].counted
    assert {hour.capacity_mw for hour in result.hours} == {1100}
    starting = evaluate(make_situation(), [Action(SMALL, 1, NOW - timedelta(minutes=5))])
    assert starting.actions[0].status == "STARTING"
    assert starting.hours[1].capacity_mw == 1115


def test_a_plan_cannot_promise_more_than_is_available():
    result = evaluate(make_situation(online=1100, available=1110), [Action(SMALL, 1, NOW)])
    assert not result.actions[0].counted
    assert "10 MW" in result.problems[0]


def test_the_smallest_sufficient_start_is_suggested_as_late_as_possible():
    assert suggest(make_situation(peak_mw=1000)) == []
    situation = make_situation(peak_mw=1070)
    actions = suggest(situation)
    assert actions == [Action(SMALL, 1, ISSUE + timedelta(hours=3, minutes=40))]
    assert evaluate(situation, actions).short_by_mw == 0
    # Partly helpful starts are still suggested, with the rest reported.
    large = make_situation(peak_mw=1110)
    assert suggest(large)[0].units == 3
    assert evaluate(large, suggest(large)).short_by_mw > 0
    # Starts that change nothing are not.
    huge = make_situation(peak_mw=1300, available=1500)
    assert suggest(huge) == []
    assert evaluate(huge, []).short_by_mw > 100


def test_impossible_plans_are_refused():
    for action, words in (
        (Action("missing", 1, NOW), "not set up"),
        (Action(SMALL, 4, NOW), "only 3 units"),
        (Action(SMALL, 0, NOW), "at least one"),
        (Action(SMALL, 1, NOW - timedelta(hours=1)), "already passed"),
        (Action(SMALL, 1, NOW + timedelta(hours=30)), "24 hours"),
    ):
        with pytest.raises(InvalidPlan, match=words):
            accept([action], NOW)
    with pytest.raises(InvalidPlan, match="only 3 units"):
        accept([Action(SMALL, 2, NOW), Action(SMALL, 2, NOW)], NOW)


def test_starts_cannot_be_backdated_or_copied_into_the_past():
    # A few minutes old means now, so the full lead time still applies.
    assert accept([Action(SMALL, 1, NOW - timedelta(minutes=4))], NOW) == [Action(SMALL, 1, NOW)]
    shared = Action(SMALL, 1, NOW - timedelta(hours=1))
    assert accept([shared], NOW, [shared]) == [shared]
    with pytest.raises(InvalidPlan, match="already passed"):
        accept([shared, shared], NOW, [shared])


def test_nothing_is_credited_to_the_hour_underway_or_without_known_headroom():
    due = Action(SMALL, 1, NOW - timedelta(minutes=19))  # online at 2:21, during the 2 pm hour
    result = evaluate(make_situation(), [due])
    assert result.hours[0].capacity_mw == 1100
    assert result.hours[1].capacity_mw == 1115
    unknown = evaluate(make_situation(available=None), [Action(SMALL, 1, NOW)])
    assert {hour.capacity_mw for hour in unknown.hours} == {1100}
    assert "not known" in unknown.problems[0]
    assert suggest(make_situation(peak_mw=1070, available=None)) == []


def test_an_hour_too_soon_to_help_does_not_inflate_the_suggestion():
    situation = make_situation(peak_mw=1200, peak_hour=0)
    later = make_forecast(1070, 6).points[6]  # one unit is enough for this hour
    points = situation.forecast.points
    forecast = replace(situation.forecast, points=(*points[:6], later, *points[7:]))
    situation = replace(situation, forecast=forecast)
    actions = suggest(situation)
    assert [(item.block_id, item.units) for item in actions] == [(SMALL, 1)]
    result = evaluate(situation, actions)
    assert result.too_late == (points[0].target_hour,)
    assert result.highest_chance_percent < 20 and result.short_by_mw == 0
    assert result.hours[0].level == "ACT"  # still shown for what it is
    only_now = make_situation(peak_mw=1200, peak_hour=0)
    assert suggest(only_now) == [] and evaluate(only_now, []).too_late


def test_every_block_is_considered_however_many_there_are(monkeypatch):
    # Only the last, largest block fits both the need and the headroom.
    sizes = ",".join(["300"] * 11 + ["60"])
    monkeypatch.setattr(settings, "CAPACITY_PLAN_HEAVY_BLOCKS_MW", sizes)
    situation = make_situation(peak_mw=1115, available=1160)
    actions = suggest(situation)
    assert [item.block_id for item in actions] == ["heavy-start-12"]
    assert evaluate(situation, actions).short_by_mw == 0


# -- stored data -----------------------------------------------------------


@pytest.fixture
def store(monkeypatch):
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    return TelemetryStore(sessionmaker(engine, expire_on_commit=False))


class Registry:
    def get(self, version):
        fit = GapFit("model", 0.9, UNCERTAINTY, None, {})
        return type("Bundle", (), {"simulated": False, "fits": {(WEATHER, gap): fit for gap in range(1, 29)}})()


def read(store, start, end, minutes=1, changes=None):
    tags = tag_map()
    rows = []
    steps = int((end - start) / timedelta(minutes=minutes))
    for name in FIELDS:
        for i in range(steps + 1):
            at = start + i * timedelta(minutes=minutes)
            value = VALUES[name] + 2 * np.sin(i / 7) + 0.01 * (i % 5)
            value = (changes or {}).get((name, at), value)
            rows.append(RawReading(tags[name], at, str(value), "good", ""))
    by_tag = {tag: name for name, tag in tags.items()}
    store.add_raw(rows, by_tag, end, LIVE_SOURCE)
    for name in FIELDS:
        store.rebuild(name, start, end, end)


def test_two_people_cannot_overwrite_each_other(store):
    plans = PlanStore(store.session_factory)
    first = plans.save(0, [Action(SMALL, 1, NOW)], "Shift A", "Evening peak", NOW)
    with pytest.raises(PlanChanged):
        plans.save(0, [], "Shift B", "", NOW)
    # Both read the same version, then both write.
    other = PlanStore(store.session_factory)
    other.current = lambda: first
    second = plans.save(first.id, [], "Shift A", "", NOW)
    with pytest.raises(PlanChanged):
        other.save(first.id, [Action(SMALL, 2, NOW)], "Shift B", "", NOW)
    assert plans.current().id == second.id
    assert actions_of(plans.during(NOW, NOW + timedelta(hours=1))[0]) == [Action(SMALL, 1, NOW)]


def test_finished_starts_leave_the_plan_after_two_hours():
    old, recent = Action(SMALL, 1, NOW - timedelta(hours=3)), Action(SMALL, 1, NOW)
    assert still_relevant([old, recent], NOW) == [recent]


def test_live_picture_has_risk_plan_and_suggestion(store):
    read(store, NOW - timedelta(minutes=30), NOW)
    ForecastService(telemetry=store, registry=Registry()).save(make_forecast(1090), NOW)
    PlanStore(store.session_factory).save(
        0, [Action(SMALL, 3, ISSUE + timedelta(hours=3))], "Shift A", "", NOW
    )
    seen = build_overview(store, Registry(), NOW)
    assert seen.state == "LIVE"
    assert seen.forecast.peak.expected_mw == 1090
    assert seen.forecast.peak.hours_ahead == 4
    assert seen.forecast.peak.hour.isoformat() == "2026-05-20T18:00:00-04:00"
    assert seen.forecast.peak.chance_short_percent > seen.forecast.peak.planned_chance_short_percent
    assert seen.suggestion.needed and seen.suggestion.actions
    assert seen.plan.actions[0].status == "PLANNED"
    assert seen.risk_as_of is not None
    assert seen.replay_day is None
    json.loads(seen.model_dump_json())


def test_ended_hours_disappear_from_an_older_forecast(store):
    read(store, NOW - timedelta(minutes=30), NOW)
    forecast = make_forecast(1090, peak_hour=0, issue=ISSUE - timedelta(hours=1))
    ForecastService(telemetry=store, registry=Registry()).save(forecast, NOW)
    seen = build_overview(store, Registry(), NOW)
    assert seen.forecast.hours[0].hours_ahead == 0
    assert seen.forecast.hours[0].hour.hour == 14
    assert seen.forecast.peak.expected_mw == 950  # the 1090 MW hour is over
    later = build_overview(store, Registry(), NOW + timedelta(hours=2))
    assert not later.forecast.available


def test_an_unconfirmed_capacity_reading_pauses_the_risk(store):
    # Capacity falls 600 MW at once: a trip or a fault. Do not say "normal".
    read(store, NOW - timedelta(minutes=30), NOW, changes={(ONLINE, NOW): 500.0})
    ForecastService(telemetry=store, registry=Registry()).save(make_forecast(), NOW)
    seen = build_overview(store, Registry(), NOW)
    assert seen.state == "DELAYED"
    assert "confirmed" in seen.risk_reason
    assert seen.forecast.available
    assert seen.forecast.hours[0].risk is None
    assert not seen.suggestion.available


def test_a_falling_availability_reading_pauses_suggestions(store):
    read(store, NOW - timedelta(minutes=30), NOW, changes={(AVAILABLE, NOW): 500.0})
    ForecastService(telemetry=store, registry=Registry()).save(make_forecast(1090), NOW)
    seen = build_overview(store, Registry(), NOW)
    assert not seen.suggestion.available and "confirmed" in seen.risk_reason


def test_a_forecast_from_simulated_readings_gives_no_risk_on_real_ones(store, monkeypatch):
    read(store, NOW - timedelta(minutes=30), NOW)
    ForecastService(telemetry=store, registry=Registry()).save(make_forecast(1090), NOW)
    monkeypatch.setattr(store, "collected_source", lambda: SIMULATOR_SOURCE)
    seen = build_overview(store, Registry(), NOW)
    assert not seen.suggestion.available and seen.forecast.hours[0].risk is None


def test_hours_ahead_at_the_exact_hour(store):
    read(store, ISSUE - timedelta(minutes=30), ISSUE)
    ForecastService(telemetry=store, registry=Registry()).save(make_forecast(), ISSUE)
    seen = build_overview(store, Registry(), ISSUE)
    assert [hour.hours_ahead for hour in seen.forecast.hours[:3]] == [0, 1, 2]


def test_when_scada_stops_only_an_earlier_day_is_offered(store):
    read(store, NOW - timedelta(hours=40), NOW, minutes=5)
    ForecastService(telemetry=store, registry=Registry()).save(make_forecast(1090), NOW)
    PlanStore(store.session_factory).save(0, [Action(SMALL, 1, NOW)], "Shift A", "", NOW)
    seen = build_overview(store, Registry(), NOW + timedelta(minutes=30))
    assert seen.state == "REPLAY"
    assert seen.replay_day == date(2026, 5, 19)
    assert seen.fields[DEMAND].observed_at is not None  # the last good reading, with its time
    assert all(hour.risk is None and hour.planned_risk is None for hour in seen.forecast.hours)
    assert not seen.suggestion.available and not seen.suggestion.actions
    assert seen.plan.actions[0].status == "UNKNOWN"
    assert seen.plan.highest_chance_percent is None


def test_a_past_day_shows_readings_with_the_forecasts_made_then(store):
    spike = datetime(2026, 5, 19, 23, 1)
    read(store, NOW - timedelta(hours=40), NOW, changes={(DEMAND, spike): 1009.0})
    service = ForecastService(telemetry=store, registry=Registry())
    made = datetime(2026, 5, 19, 12)
    service.save(make_forecast(1040, issue=made), made + timedelta(minutes=1))
    service.save(make_forecast(1050), NOW)
    midnight = datetime(2026, 5, 19, 4)
    for minutes in (70, 10):  # two from the night before, of which only the last is needed
        issue = (midnight - timedelta(minutes=minutes)).replace(minute=0)
        service.save(make_forecast(1000 + minutes, issue=issue), midnight - timedelta(minutes=minutes))
    day = day_record(store, date(2026, 5, 19))
    assert len(day["hourly_demand"]) >= 20
    assert len(day["fields"][DEMAND]["points"]) <= 288
    assert {point["at"].date() for point in day["fields"][DEMAND]["points"]} == {day["day"]}
    # Thinning to five minutes must not hide the true peak.
    assert day["fields"][DEMAND]["highest"]["value"] == 1009.0
    assert [run["hours"][4]["expected_mw"] for run in day["forecasts"]] == [1010, 1040]
    assert day_record(store, date(2026, 1, 1)) is None
    api.DayRecord(**day)


def test_a_plan_made_the_night_before_is_part_of_the_day(store):
    read(store, NOW - timedelta(hours=40), NOW)
    plans = PlanStore(store.session_factory)
    midnight = datetime(2026, 5, 19, 4)
    old = plans.save(0, [], "Shift A", "", midnight - timedelta(hours=9))
    late = midnight - timedelta(minutes=30)
    start = Action(SMALL, 1, midnight + timedelta(hours=2))
    plans.save(old.id, [start], "Shift B", "", late)
    kept = day_record(store, date(2026, 5, 19))["plans"]
    assert [item["author"] for item in kept] == ["Shift B"]
    assert kept[0]["actions"][0]["block_id"] == SMALL


def test_risk_covered_only_by_a_start_under_way_is_still_known():
    now = ISSUE + timedelta(minutes=50)  # the risky hour begins in ten minutes
    situation = replace(
        make_situation(peak_mw=1080, peak_hour=1), now=now, online_observed_at=now
    )
    under_way = Action(SMALL, 3, now - timedelta(minutes=15))
    baseline, planned = evaluate(situation, []), evaluate(situation, [under_way])
    assert baseline.too_late == (ISSUE + timedelta(hours=1),)
    assert baseline.highest_chance_percent < 20  # so this alone would hide it
    assert planned.too_late == ()


def test_an_unconfirmed_jump_is_not_a_days_peak(store):
    end = datetime(2026, 5, 20, 3, 59)
    read(store, end - timedelta(hours=3), end, changes={(DEMAND, end): 1700.0})
    assert day_record(store, date(2026, 5, 19))["fields"][DEMAND]["highest"]["value"] < 1010


def test_imported_days_are_replayed_by_the_hour(store):
    start = datetime(2026, 2, 1, 4)
    hours = {start + timedelta(hours=h): 900.0 + h for h in range(30)}
    store.import_hours(DEMAND, hours, "export")
    assert stored_days(store) == {date(2026, 2, 1): 24, date(2026, 2, 2): 6}
    assert replay_day(store, date(2026, 2, 3)) == date(2026, 2, 1)  # 2 February is incomplete
    assert day_record(store, date(2026, 2, 1))["fields"][DEMAND]["detail"] == "hours"


# -- API -------------------------------------------------------------------


@pytest.fixture
def server(store, monkeypatch):
    monkeypatch.setattr(api, "TelemetryStore", lambda: store)
    monkeypatch.setattr(api, "PlanStore", lambda: PlanStore(store.session_factory))
    monkeypatch.setattr(api, "registry", Registry())
    monkeypatch.setattr(api, "utc_now", lambda: NOW)
    monkeypatch.setattr(overview_module, "utc_now", lambda: NOW)
    return store


def request(units=1, start="2026-05-20T17:30:00", **values):
    return api.PlanSave(
        replaces=values.pop("replaces", 0),
        actions=[{"block_id": SMALL, "units": units, "start_at": start}],
        **values,
    )


def test_testing_a_plan_saves_nothing_and_needs_current_data(server):
    with pytest.raises(HTTPException) as caught:
        api._test(request())
    assert caught.value.status_code == 409
    read(server, NOW - timedelta(minutes=30), NOW)
    ForecastService(telemetry=server, registry=Registry()).save(make_forecast(1070), NOW)
    result = api._test(request())
    # 5:30 pm in Trinidad plus 20 minutes is in time for the 6 pm hour.
    assert result.actions[0].online_at.isoformat() == "2026-05-20T17:50:00-04:00"
    assert result.hours[4].capacity_mw - result.hours[3].capacity_mw == 15
    assert PlanStore(server.session_factory).current() is None


def test_saving_reports_conflicts_and_bad_input(server):
    assert api._save(request(), "Shift A").version == 1
    for bad, code in ((request(), 409), (request(units=9, replaces=1), 422)):
        with pytest.raises(HTTPException) as caught:
            api._save(bad, "Shift B")
        assert caught.value.status_code == code
    assert api._save(request(replaces=1), "Shift B").version == 2


def test_a_shared_start_under_way_can_be_tested_as_well_as_saved(server, monkeypatch):
    read(server, NOW - timedelta(minutes=30), NOW)
    ForecastService(telemetry=server, registry=Registry()).save(make_forecast(1070), NOW)
    PlanStore(server.session_factory).save(
        0, [Action(SMALL, 1, NOW - timedelta(minutes=10))], "Shift A", "", NOW
    )
    under_way = request(start="2026-05-20T14:10:00", replaces=1)
    result = api._test(under_way)
    assert result.actions[0].status == "STARTING"
    assert result.simulated is False
    assert api._save(under_way, "Shift A").version == 2


# -- pushed updates --------------------------------------------------------


class Body:
    def __init__(self, value):
        self.value = value

    def model_dump_json(self):
        return json.dumps(self.value)


def test_screens_get_changes_beats_and_problems(monkeypatch):
    state = {"n": 1}

    def build():
        if state["n"] is None:
            raise RuntimeError("database is locked at C:/secret")
        return Body({"n": state["n"]})

    async def scenario():
        hub = stream.LiveHub(build)
        screen = hub.subscribe(beat_seconds=0.05)
        assert "starting" in await anext(screen)
        await hub.refresh()
        first = await anext(screen)
        assert first.startswith("event: overview")
        assert json.loads(first.split("data: ")[1])["overview"] == {"n": 1}
        await hub.refresh()  # nothing changed, so only a beat follows
        assert (await anext(screen)).startswith("event: beat")
        for n in (2, 3):
            state["n"] = n
            await hub.refresh()
        assert '{"n": 3}' in await anext(screen)  # skips straight to the newest
        state["n"] = None
        await hub.refresh()
        problem = await anext(screen)
        assert problem.startswith("event: problem") and "secret" not in problem
        state["n"] = 3
        await hub.refresh()
        assert (await anext(screen)).startswith("event: overview")
        hub._sampled -= stream.STUCK_SECONDS + 1
        assert "stopped updating" in await anext(screen)
        await hub.refresh()  # the same picture as before, but screens must hear it is back
        assert (await anext(screen)).startswith("event: overview")

    asyncio.run(scenario())


def test_a_slow_build_is_not_called_fresh_and_never_blocks_a_save(monkeypatch):
    monkeypatch.setattr(stream, "STUCK_SECONDS", 0.05)
    monkeypatch.setattr(stream, "BUILD_SECONDS", 30)
    builds = []

    def build():
        builds.append(1)
        time.sleep(0.1)
        return Body({"n": 1})

    async def scenario():
        hub = stream.LiveHub(build)
        await hub.refresh()
        assert "stopped updating" in hub.message()
        loop = asyncio.create_task(hub.run())
        await asyncio.sleep(0.15)
        before = time.monotonic()
        hub.nudge()
        assert time.monotonic() - before < 0.05
        await asyncio.sleep(0.2)
        assert len(builds) == 3  # the nudge did not wait for the next round
        loop.cancel()

    asyncio.run(scenario())


def test_nothing_in_the_api_can_control_plant():
    writes = {
        (method, route.path)
        for route in api.router.routes
        for method in route.methods
        if method not in ("GET", "HEAD")
    }
    assert writes == {("POST", "/plan/test"), ("POST", "/plan")}
    assert settings.CAPACITY_RISK_REQUIRED_RESERVE_MW == 30
