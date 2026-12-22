from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import forecast as api
from app.forecasting.registry import ModelRegistry
from app.forecasting.service import Forecast, ForecastPoint, ForecastService, HourRisk
from app.main import app
from app.models.base import Base
from app.telemetry.clock import hour_floor
from app.telemetry.fields import FIELDS, ONLINE
from app.telemetry.state import DataState, FieldState, TelemetryState
from app.telemetry.store import TelemetryStore

NOW = datetime(2026, 5, 20, 18, 20)


@pytest.fixture
def store(tmp_path, monkeypatch):
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    store = TelemetryStore(sessionmaker(engine, expire_on_commit=False))
    monkeypatch.setattr(api, "TelemetryStore", lambda: store)
    monkeypatch.setattr(api, "registry", ModelRegistry(tmp_path))
    monkeypatch.setattr(api, "utc_now", lambda: NOW)
    monkeypatch.setattr(
        api,
        "capacity_risk",
        lambda forecast, registry, online: [
            HourRisk(p.target_hour, online - 30 - p.expected_mw, 10.0 + p.horizon_hours, "NORMAL")
            for p in forecast.points
        ],
    )
    return store


def set_state(monkeypatch, state):
    fields = {
        name: FieldState(name, state, 1200.0 if name == ONLINE else 1000.0, NOW, 0, "GOOD")
        for name in FIELDS
    }
    monkeypatch.setattr(
        api, "telemetry_state", lambda store, now: TelemetryState(state, now, fields, "")
    )


def issue(store, hour):
    ForecastService(telemetry=store, registry=object()).save(
        Forecast(
            hour,
            hour,
            "20260518T060000Z",
            True,
            tuple(
                ForecastPoint(hour + timedelta(hours=h), h, h + 1, 1000.0 + h, 980.0, 1050.0, 15.0)
                for h in range(25)
            ),
        ),
        NOW,
    )


def test_without_a_forecast_the_reason_is_given(store, monkeypatch):
    set_state(monkeypatch, DataState.REPLAY)
    body = api._forecast().model_dump(mode="json")
    assert body["available"] is False
    assert body["reason"]
    assert body["hours"] == []
    model = api._model().model_dump(mode="json")
    assert model["available"] is False
    assert "trained" in model["reason"]


def test_forecast_is_in_trinidad_time_with_peak_and_risk(store, monkeypatch):
    set_state(monkeypatch, DataState.LIVE)
    issue(store, hour_floor(NOW))
    body = api._forecast().model_dump(mode="json")
    assert body["available"] is True
    assert len(body["hours"]) == 25
    assert body["hours"][0]["hour"] == "2026-05-20T14:00:00-04:00"
    assert body["next_peak"]["hours_ahead"] == 24
    assert body["next_peak"]["margin_mw"] == 146.0
    assert body["highest_risk"]["chance_short_percent"] == 34.0


def test_old_capacity_never_produces_a_risk(store, monkeypatch):
    set_state(monkeypatch, DataState.REPLAY)
    issue(store, hour_floor(NOW))
    body = api._forecast().model_dump(mode="json")
    assert body["available"] is True
    assert body["highest_risk"] is None
    assert body["hours"][0]["risk"] is None
    assert "SCADA" in body["risk_reason"]


def test_an_old_forecast_is_not_served(store, monkeypatch):
    set_state(monkeypatch, DataState.LIVE)
    issue(store, hour_floor(NOW) - timedelta(hours=3))
    assert api._forecast().model_dump(mode="json")["available"] is False


def test_routes_are_published():
    paths = app.openapi()["paths"]
    for path in ("", "/accuracy", "/model"):
        assert f"/api/v1/forecast{path}" in paths
    days = paths["/api/v1/forecast/accuracy"]["get"]["parameters"][0]["schema"]
    assert (days["minimum"], days["maximum"]) == (1, 90)
