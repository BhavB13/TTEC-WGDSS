import asyncio
import socket
import threading
import time
from dataclasses import replace
from datetime import datetime, timedelta

import pytest
import uvicorn
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from pydantic import ValidationError

from app.core.config import Settings
from app.models import Base
from app.models.telemetry import TelemetryClean, TelemetryRaw
from app.providers.grid_provider_factory import create_grid_provider
from app.providers.scada_api_grid_provider import ScadaApiGridProvider
from app.simulator.scada_api import Faults, ScadaSimulator, create_app
from app.telemetry.client import RawReading, ReadingBatch, ScadaApiClient, ScadaApiError
from app.telemetry.collector import TelemetryCollector
from app.telemetry.fields import DEMAND, FIELDS, SPIN, tag_map
from app.telemetry.state import DataState, telemetry_state
from app.telemetry.store import TelemetryStore

START = datetime(2026, 6, 3, 14, 0)


class Clock:
    def __init__(self, now=START):
        self.now = now

    def __call__(self):
        return self.now

    def advance(self, **kwargs):
        self.now += timedelta(**kwargs)


class DirectSource:
    """The simulator without the network, recording what was asked for."""

    def __init__(self, simulator):
        self.simulator, self.requests = simulator, []

    def fetch(self, tags, start, end):
        self.requests.append((tuple(tags), start, end))
        if self.simulator.faults.offline:
            raise ScadaApiError("SCADA API unreachable (ConnectionError)")
        return ReadingBatch([
            RawReading(r["tag"], datetime.fromisoformat(r["timestamp"][:-1]), r["value"],
                       str(r["value"]), r["quality"], r["unit"])
            for r in self.simulator.readings(tags, start, end)
        ])


class System:
    def __init__(self, **values):
        engine = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
        Base.metadata.create_all(engine)
        self.sessions = sessionmaker(bind=engine, expire_on_commit=False)
        self.config = Settings(
            _env_file=None, **{"SCADA_API_MAX_BACKFILL_HOURS": 6, "SCADA_API_CHUNK_HOURS": 6, **values}
        )
        self.clock = Clock()
        self.simulator = ScadaSimulator(self.clock)
        self.source = DirectSource(self.simulator)
        self.store = TelemetryStore(self.sessions, self.config)
        self.collector = self.new_collector()

    def new_collector(self):
        return TelemetryCollector(self.source, self.store, self.config, self.clock)

    def state(self):
        return telemetry_state(self.store, self.clock(), self.config)

    def poll(self, minutes=1):
        for _ in range(minutes):
            self.clock.advance(minutes=1)
            result = self.collector.collect_once()
        return result

    def count(self, model, *where):
        with self.sessions() as session:
            return session.scalar(select(func.count()).select_from(model).where(*where))


@pytest.fixture
def system():
    return System()


def test_first_run_backfills_and_goes_live(system):
    assert system.collector.collect_once().ok
    state = system.state()
    assert state.state is DataState.LIVE
    assert set(state.fields) == set(FIELDS)
    assert system.count(TelemetryRaw) == 5 * 361
    hours = system.store.hourly(DEMAND, START - timedelta(hours=6), START)
    assert [row.status for row in hours] == ["GOOD"] * 6
    assert all(row.coverage == 1 for row in hours)
    # All five quantities share one request.
    assert len(system.source.requests) == 1


def test_polling_adds_only_new_readings(system):
    system.collector.collect_once()
    before = system.count(TelemetryRaw)
    system.poll(3)
    assert system.count(TelemetryRaw) == before + 15
    system.collector.collect_once()
    assert system.count(TelemetryRaw) == before + 15


def test_outage_is_visible_then_fully_recovered(system):
    system.collector.collect_once()
    system.simulator.faults.offline = True
    assert not system.poll(5).ok
    assert system.state().state is DataState.DELAYED
    system.poll(85)
    assert system.state().state is DataState.REPLAY
    assert system.collector.health.consecutive_failures == 90
    assert system.collector.delay_seconds() == 300

    system.simulator.faults.offline = False
    assert system.poll().ok
    assert system.state().state is DataState.LIVE
    assert system.collector.delay_seconds() == 60
    assert system.store.missing_hours(DEMAND, START - timedelta(hours=6), START + timedelta(hours=1)) == []


def test_restart_resumes_from_saved_progress(system):
    system.collector.collect_once()
    system.clock.advance(hours=2)
    system.source.requests.clear()
    system.collector = system.new_collector()
    assert system.collector.collect_once().ok
    assert min(start for _, start, _ in system.source.requests) >= START - timedelta(minutes=5)
    assert system.store.missing_hours(DEMAND, START, START + timedelta(hours=2)) == []


def test_readings_that_never_existed_are_not_invented(system):
    system.simulator.faults = Faults(
        lost_from=START - timedelta(hours=3), lost_until=START - timedelta(hours=2)
    )
    system.collector.collect_once()
    missing = system.store.missing_hours(DEMAND, START - timedelta(hours=6), START)
    assert missing == [START - timedelta(hours=3)]


def test_late_history_is_picked_up_by_the_rescan(system):
    system.simulator.faults = Faults(
        lost_from=START - timedelta(hours=3), lost_until=START - timedelta(hours=2)
    )
    system.collector.collect_once()
    system.simulator.faults = Faults()
    system.poll(2)
    assert system.store.missing_hours(DEMAND, START - timedelta(hours=6), START)
    system.poll(30)
    assert system.store.missing_hours(DEMAND, START - timedelta(hours=6), START) == []


def test_delayed_feed_is_labelled_delayed(system):
    system.simulator.faults.delay_seconds = 400
    system.collector.collect_once()
    state = system.state()
    assert state.state is DataState.DELAYED
    assert "Late readings" in state.reason
    # Always late must not mean ever later.
    ages = set()
    for _ in range(12):
        system.poll()
        ages.add(system.state().fields[DEMAND].age_seconds)
    assert ages <= {420, 480}
    assert system.state().state is DataState.DELAYED


def test_spike_is_held_back_then_rejected_but_kept_raw(system):
    system.collector.collect_once()
    system.simulator.faults.spike_at = START + timedelta(minutes=1)
    system.poll()
    demand = system.state().fields[DEMAND]
    assert demand.value > 900
    assert demand.held_back == ("unconfirmed_jump",)
    # The old value is still shown, but never as a current one.
    assert system.state().state is DataState.DELAYED
    status = asyncio.run(ScadaApiGridProvider(system.store, system.clock).get_grid_status())
    assert status.quality_status == "STALE"
    system.poll()
    assert system.state().fields[DEMAND].held_back == ()
    spike = (TelemetryClean.field == DEMAND, TelemetryClean.status == "REJECTED")
    assert system.count(TelemetryClean, *spike) == 1
    assert system.count(TelemetryRaw, TelemetryRaw.field == DEMAND, TelemetryRaw.value == 0) == 1


def test_frozen_sensor_stops_counting_as_live(system):
    system.collector.collect_once()
    system.simulator.faults.frozen_since = START
    system.poll(40)
    assert system.state().state is DataState.REPLAY
    assert "stuck" in system.state().fields[DEMAND].held_back


def test_bad_source_quality_is_not_shown_as_current(system):
    system.collector.collect_once()
    good = system.state().fields[SPIN].value
    system.simulator.faults.bad_quality_since = START + timedelta(minutes=1)
    system.poll(4)
    assert system.state().state is DataState.DELAYED
    assert system.state().fields[SPIN].value == good


def test_cleaning_rebuild_is_repeatable(system):
    system.collector.collect_once()
    first = [(r.observed_at, r.value, r.status) for r in system.store.readings(DEMAND, START - timedelta(hours=6), START)]
    system.store.rebuild(DEMAND, START - timedelta(hours=6), START, START)
    again = [(r.observed_at, r.value, r.status) for r in system.store.readings(DEMAND, START - timedelta(hours=6), START)]
    assert first == again


def test_import_never_replaces_live_hours(system):
    system.collector.collect_once()
    hour = START - timedelta(hours=2)
    live = system.store.hourly(DEMAND, hour, START)[0].value
    written = system.store.import_hours(DEMAND, {hour: 1.0, hour - timedelta(days=9): 1111.0}, "csv")
    assert written == 1
    assert system.store.hourly(DEMAND, hour, START)[0].value == live


def test_crash_between_saving_and_judging_loses_nothing(system, monkeypatch):
    def crash(*_):
        raise RuntimeError("power cut")

    with monkeypatch.context() as patch:
        patch.setattr(system.store, "rebuild", crash)
        assert not system.collector.collect_once().ok
    assert system.count(TelemetryRaw) == 5 * 361
    assert system.count(TelemetryClean) == 0
    assert system.new_collector().collect_once().ok
    assert system.count(TelemetryRaw) == 5 * 361
    assert system.store.missing_hours(DEMAND, START - timedelta(hours=6), START) == []


def test_source_may_revise_a_reading_back_to_its_first_value(system):
    tag = tag_map()[DEMAND]
    for value in (1000.0, 1000.0, 1100.0, 1000.0):
        reading = RawReading(tag, START, value, str(value), "Good", "MW")
        waiting = system.store.add_raw([reading], {tag: DEMAND}, START)
        if waiting:
            system.store.rebuild(DEMAND, START, START, START)
    assert system.count(TelemetryRaw) == 3
    assert [row.value for row in system.store.readings(DEMAND, START, START)] == [1000.0]


@pytest.mark.parametrize("name", ["SCADA_API_CHUNK_HOURS", "SCADA_API_POLL_SECONDS"])
def test_settings_that_would_stall_collection_are_refused(name):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{name: 0})


def test_simulated_and_real_readings_never_mix(system):
    system.collector.collect_once()
    assert system.state().simulated is False
    real = system.source.fetch
    system.source.fetch = lambda *args: replace(real(*args), simulated=True)
    assert not system.poll().ok
    assert "separate database" in system.collector.health.last_error


@pytest.mark.asyncio
async def test_grid_provider_serves_live_and_refuses_old_data(system):
    system.collector.collect_once()
    provider = ScadaApiGridProvider(system.store, system.clock)
    status = await provider.get_grid_status()
    assert status.quality_status == "GOOD"
    assert status.timestamp.utcoffset() == timedelta(hours=-4)
    system.clock.advance(minutes=30)
    with pytest.raises(RuntimeError, match="No recent SCADA reading"):
        await provider.get_grid_status()


@pytest.mark.parametrize("name", ["scada", "historian"])
def test_unconfigured_connectors_still_fail_closed(name):
    with pytest.raises(RuntimeError, match="no live connector"):
        create_grid_provider(name)


def test_whole_path_over_real_http(system):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = uvicorn.Server(
        uvicorn.Config(create_app(system.simulator, "secret", page_size=700), port=port, log_level="error")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started and time.monotonic() < deadline:
            time.sleep(0.02)
        values = dict(
            SCADA_API_URL=f"http://127.0.0.1:{port}/readings",
            SCADA_API_AUTH_MODE="bearer",
            SCADA_API_MAX_BACKFILL_HOURS=6,
        )
        good = Settings(_env_file=None, SCADA_API_TOKEN="secret", **values)
        client = ScadaApiClient(good)
        assert TelemetryCollector(client, system.store, good, system.clock).collect_once().ok
        assert system.count(TelemetryRaw) == 5 * 361
        assert system.state().state is DataState.LIVE
        assert system.state().simulated is True
        status = asyncio.run(ScadaApiGridProvider(system.store, system.clock).get_grid_status())
        assert "Mock" in status.source_provider
        wrong = Settings(_env_file=None, SCADA_API_TOKEN="wrong", **values)
        with pytest.raises(ScadaApiError, match="HTTP 401"):
            ScadaApiClient(wrong).fetch([tag_map()[DEMAND]], START, START)
    finally:
        server.should_exit = True
        thread.join(5)
