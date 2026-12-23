"""Demand forecasting: no look-ahead, honest ranges, safe model changes."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date, datetime, timedelta

import numpy as np
import pytest
import requests
from sqlalchemy import create_engine, update
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.forecasting import retrain as retraining
from app.forecasting import registry as registry_module
from app.forecasting import training, weather
from app.forecasting.dataset import Frame, empty_weather
from app.forecasting.features import features_for
from app.forecasting.holidays import holidays
from app.forecasting.registry import ModelRegistry, NoModel
from app.forecasting.runner import ForecastRunner
from app.forecasting.service import (
    ForecastService,
    ForecastUnavailable,
)
from app.forecasting.weather import DAY1, LATEST, MODELS, POINTS, WeatherStore, hand_set_weights
from app.models.base import Base
from app.models.forecasting import PointWeather
from app.telemetry.fields import DEMAND, TEMPERATURE
from app.telemetry.store import TelemetryStore

START = datetime(2026, 1, 5, 4)  # midnight in Trinidad
HOURS = 24 * 7 * 18


def make_frame(hours: int = HOURS, seed: int = 0, point: str | None = None) -> Frame:
    """Demand driven by habit, weather and slowly fading surprises."""

    rng = np.random.default_rng(seed)
    clock = np.arange(hours)
    fields = empty_weather(hours)
    days = hours // 24 + 1
    warm = np.repeat(rng.normal(0, 1.5, days), 24)[:hours]
    local = np.stack([np.repeat(rng.normal(0, 1.5, days), 24)[:hours] for _ in POINTS])
    daily = np.sin(2 * np.pi * (clock % 24 - 8) / 24)
    fields["temperature_c"] = 27 + 3 * daily + warm + local
    for name, level in (("humidity_percent", 75), ("cloud_percent", 40), ("rain_mm", 0.2)):
        fields[name] = np.full((len(POINTS), hours), float(level))
    fields["sunshine_wm2"] = np.maximum(0, 700 * daily) + np.zeros((len(POINTS), 1))
    frame = Frame(START, np.zeros(hours), np.zeros(hours), fields, hand_set_weights())
    surprise = np.zeros(hours)
    for i in range(1, hours):
        surprise[i] = 0.9 * surprise[i - 1] + rng.normal(0, 5)
    if point is None:
        heat = frame.area("temperature_c")
    else:
        heat = fields["temperature_c"][[item.id for item in POINTS].index(point)]
    weekend = np.where(frame.weekday >= 5, -60.0, 0.0)
    frame.demand = 1050 + 90 * daily + weekend + 12 * (heat - 27 - 3 * daily) + surprise
    frame.temperature = frame.area("temperature_c") - 2.0
    return frame


@pytest.fixture(scope="module")
def frame() -> Frame:
    return make_frame()


@pytest.fixture(scope="module")
def bundle(frame) -> training.Bundle:
    """Trains a few gaps and shares them, which keeps the tests quick."""

    trained = (1, 2, 4, 7, 13, 25)
    few = training.train(frame, "20260511T060000Z", gaps=trained)
    return replace(
        few,
        fits={
            (variant, gap): few.fits[variant, max(item for item in trained if item <= gap)]
            for variant in (training.WEATHER, training.NO_WEATHER)
            for gap in range(1, training.MAX_GAP + 1)
        },
    )


# -- calendar --------------------------------------------------------------


def test_holidays_include_moving_and_observed_days():
    days = holidays(2026, "")
    for day in (
        date(2026, 2, 16),  # Carnival Monday
        date(2026, 2, 17),
        date(2026, 3, 20),  # Eid-ul-Fitr
        date(2026, 4, 3),  # Good Friday
        date(2026, 4, 6),  # Easter Monday
        date(2026, 6, 4),  # Corpus Christi
        date(2026, 11, 9),  # Divali fell on a Sunday
    ):
        assert day in days
    assert date(2025, 10, 20) in holidays(2025, "")
    assert date(2026, 7, 7) in holidays(2026, "2026-07-07")
    assert date(2026, 7, 7) not in days


# -- features --------------------------------------------------------------


@pytest.mark.parametrize("gap", [1, 2, 7, 24, 25, 28])
@pytest.mark.parametrize("with_weather", [True, False])
def test_features_never_see_past_the_newest_known_hour(frame, gap, with_weather):
    target = len(frame) - 40
    future = target - gap + 1
    changed = replace(
        frame,
        demand=frame.demand.copy(),
        temperature=frame.temperature.copy(),
        weather={name: values.copy() for name, values in frame.weather.items()},
    )
    changed.demand[future:] = 5000
    changed.temperature[future:] = 60
    for values in changed.weather.values():
        values[:, target + 1 :] = 999
    before = features_for(frame, gap, with_weather=with_weather)
    after = features_for(changed, gap, with_weather=with_weather)
    np.testing.assert_array_equal(before.numbers[target], after.numbers[target])
    np.testing.assert_array_equal(before.by_hour[target], after.by_hour[target])
    assert before.anchor[target] == after.anchor[target]


def test_missing_weather_stays_missing_and_partial_weather_is_reweighted(frame):
    fields = {name: values.copy() for name, values in frame.weather.items()}
    fields["temperature_c"][:, 100] = np.nan
    fields["temperature_c"][:2, 101] = np.nan
    area = replace(frame, weather=fields).area("temperature_c")
    assert np.isnan(area[100])
    assert np.isfinite(area[101])


# -- training --------------------------------------------------------------


def test_model_beats_simple_rules_and_its_range_holds(frame):
    split = len(frame) - 24 * 21
    trained = training.train(
        replace(
            frame,
            demand=frame.demand[:split],
            temperature=frame.temperature[:split],
            weather={name: values[:, :split] for name, values in frame.weather.items()},
        ),
        "early",
        gaps=[4],
    )
    fit = trained.fits[training.WEATHER, 4]
    assert fit.method == "model"
    rows = np.arange(len(frame)) >= split + 4
    predicted = trained.predict(frame, 4, rows, with_weather=True)
    actual = frame.demand[rows]
    features = features_for(frame, 4, with_weather=True)
    assert training.mae(actual, predicted) < 0.9 * training.mae(
        actual, training.simple_rule(features, fit.carry)[rows]
    )
    spread = fit.uncertainty.spread[frame.hour_of_day[rows]]
    inside = [
        fit.uncertainty.value(p, s, 0.1) <= a <= fit.uncertainty.value(p, s, 0.9)
        for p, s, a in zip(predicted, spread, actual, strict=True)
    ]
    assert 0.70 <= np.mean(inside) <= 0.90


def test_short_history_is_refused(frame):
    eleven_weeks = 24 * 77
    assert training.recent_blocks(frame.before(eleven_weeks))
    with pytest.raises(training.NotEnoughHistory, match="eleven weeks"):
        training.train(frame.before(eleven_weeks - 24), "short", gaps=[2])


def test_weights_change_only_when_they_forecast_better(frame):
    weights, evidence = training.choose_weights(frame)
    assert evidence["source"] == "hand_set"
    assert weights == hand_set_weights()

    one_point = make_frame(point="scarborough")
    weights, evidence = training.choose_weights(one_point)
    assert evidence["source"] == "learned"
    assert evidence["learned_mae"] < evidence["hand_set_mae"]
    assert max(weights, key=weights.get) == "scarborough"
    assert sum(weights.values()) == pytest.approx(1, abs=0.001)


def test_learned_weights_never_see_the_test_weeks(monkeypatch):
    one_point = make_frame(point="scarborough")
    first_test_hour = training.recent_blocks(one_point)[0][0]
    seen = []
    real = training.learn_weights

    def spy(frame, rows):
        seen.append(int(np.flatnonzero(rows).max()))
        return real(frame, rows)

    monkeypatch.setattr(training, "learn_weights", spy)
    training.choose_weights(one_point)
    assert seen == [first_test_hour - 1]


def test_challenge_trains_the_whole_candidate_on_earlier_days_only(frame, bundle, monkeypatch):
    lengths = []
    real = training.train

    def spy(earlier, *args, **kwargs):
        lengths.append(len(earlier))
        return real(earlier, *args, **kwargs)

    monkeypatch.setattr(training, "train", spy)
    week_old = replace(bundle, trained_through=frame.hour(len(frame) - 24 * 7))
    assert training.challenge(frame, week_old)["days"] == 7
    old = replace(bundle, trained_through=frame.hour(0))
    assert training.challenge(frame, old)["days"] == 14
    # Only days the active model never saw are compared.
    assert lengths == [len(frame) - 24 * 7, len(frame) - 24 * 14]
    recent = training.challenge(frame, bundle)
    assert recent["promote"] is False and "Too soon" in recent["reason"]


def test_a_worse_challenger_is_not_promoted(frame, bundle, monkeypatch):
    bundle = replace(bundle, trained_through=frame.hour(len(frame) - 24 * 7))
    poor = replace(bundle, fits={key: replace(fit, method="usual", carry=0.0)
                                 for key, fit in bundle.fits.items()})
    assert training.challenge(frame, poor)["promote"] is True

    # A candidate whose fallback rule was chosen must be judged on that rule.
    monkeypatch.setattr(training, "train", lambda *args, **kwargs: poor)
    assert training.challenge(frame, bundle)["promote"] is False


# -- registry --------------------------------------------------------------


def test_saved_models_predict_the_same_and_damage_is_noticed(tmp_path, frame, bundle):
    registry = ModelRegistry(tmp_path)
    registry.save(bundle)
    loaded = registry.load(bundle.version)
    rows = np.arange(len(frame)) >= len(frame) - 30
    for with_weather in (True, False):
        np.testing.assert_allclose(
            loaded.predict(frame, 3, rows, with_weather=with_weather),
            bundle.predict(frame, 3, rows, with_weather=with_weather),
        )
    path = tmp_path / f"{bundle.version}.npz"
    path.write_bytes(path.read_bytes()[:-1] + b"x")
    with pytest.raises(NoModel, match="damaged"):
        registry.load(bundle.version)
    registry.save(bundle)
    text = (tmp_path / f"{bundle.version}.json").read_text()
    changed = json.loads(text)
    changed["weights"]["scarborough"] = 0.9
    (tmp_path / f"{bundle.version}.json").write_text(json.dumps(changed))
    with pytest.raises(NoModel, match="damaged"):
        registry.load(bundle.version)
    (tmp_path / f"{bundle.version}.json").write_text(text[:50])
    with pytest.raises(NoModel, match="cannot be read"):
        registry.load(bundle.version)


def test_activation_rollback_and_pruning(tmp_path, bundle):
    registry = ModelRegistry(tmp_path)
    with pytest.raises(NoModel):
        registry.active()
    with pytest.raises(NoModel):
        registry.rollback()
    small = {key: replace(fit, model=None, method="usual") for key, fit in bundle.fits.items()}
    names = [f"2026050{day}T060000Z" for day in range(1, 9)]
    for name in names:
        registry.save(replace(bundle, version=name, fits=small))
    registry.activate(names[0])
    registry.activate(names[1])
    assert registry.newest() == datetime(2026, 5, 8, 6)
    registry.prune(keep=3)
    assert registry.versions() == [*names[:2], *names[-3:]]
    assert registry.rollback() == names[0]
    assert registry.active().version == names[0]
    with pytest.raises(NoModel):
        registry.load("../secrets")
    registry.save(replace(bundle, version="partial", fits={k: small[k] for k in list(small)[:3]}))
    with pytest.raises(NoModel, match="incomplete"):
        registry.activate("partial")


def test_changes_of_active_model_wait_for_each_other(tmp_path, bundle, monkeypatch):
    registry, other = ModelRegistry(tmp_path), ModelRegistry(tmp_path)
    small = {key: replace(fit, model=None, method="usual") for key, fit in bundle.fits.items()}
    names = [f"2026050{day}T060000Z" for day in range(1, 6)]
    for name in names:
        registry.save(replace(bundle, version=name, fits=small))
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(lambda pair: pair[0].activate(pair[1]),
                      zip([registry, other] * 3, names, strict=False)))
    pointer = json.loads((tmp_path / "active.json").read_text())
    assert pointer["active"] in names and pointer["previous"] in names
    assert not list(tmp_path.glob("*.tmp")) and not (tmp_path / "active.lock").exists()
    monkeypatch.setattr(registry_module, "LOCK_WAIT_SECONDS", 0.1)
    (tmp_path / "active.lock").touch()
    with pytest.raises(NoModel, match="in progress"):
        registry.rollback()


# -- weather download ------------------------------------------------------


class Reply:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


def weather_reply(params):
    names = params["hourly"].split(",")
    hours = ["2026-05-01T00:00", "2026-05-01T01:00"]
    return Reply([{"hourly": {"time": hours, **{n: [20.0, None] for n in names}}} for _ in POINTS])


def test_one_weather_model_is_enough_but_none_is_reported(monkeypatch):
    monkeypatch.setattr(weather.settings, "OPEN_METEO_API_KEY", "secret-key")

    def half(url, params, timeout):
        if params["models"] == MODELS[0]:
            raise requests.ConnectionError(f"{url}?apikey=secret-key")
        return weather_reply(params)

    rows = weather.fetch_latest(half)
    assert {row["model"] for row in rows} == {MODELS[1]}
    assert len(rows) == 2 * len(POINTS)

    def down(url, params, timeout):
        raise requests.ConnectionError(f"{url}?apikey=secret-key")

    with pytest.raises(weather.WeatherUnavailable) as caught:
        weather.fetch_latest(down)
    assert "secret-key" not in str(caught.value)


# -- issuing ---------------------------------------------------------------


@pytest.fixture
def system(tmp_path, frame, bundle):
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    telemetry, store = TelemetryStore(factory), WeatherStore(factory)
    first = len(frame) - 24 * 40
    issued = len(frame) - 25
    hours = range(first, issued)
    telemetry.import_hours(DEMAND, {frame.hour(i): float(frame.demand[i]) for i in hours}, "test")
    telemetry.import_hours(
        TEMPERATURE, {frame.hour(i): float(frame.temperature[i]) for i in hours}, "test"
    )
    store.save(
        [
            {
                "point_id": point.id,
                "model": MODELS[0],
                "lead": lead,
                "valid_hour": frame.hour(i),
                **{name: float(values[p, i]) for name, values in frame.weather.items()},
            }
            for lead in (LATEST,)
            for p, point in enumerate(POINTS)
            for i in range(first, len(frame))
        ],
        frame.hour(issued),
    )
    registry = ModelRegistry(tmp_path)
    registry.save(bundle)
    registry.activate(bundle.version)
    service = ForecastService(telemetry, store, registry)
    service.now = frame.hour(issued) + timedelta(minutes=20)
    return service


def test_forecast_covers_this_hour_and_the_next_24(system, frame):
    result = system.forecast(system.now)
    assert [point.horizon_hours for point in result.points] == list(range(25))
    assert result.weather_used
    assert result.data_through == result.issue_hour
    assert result.points[0].gap == 1
    actual = frame.demand[-25:]
    expected = np.array([point.expected_mw for point in result.points])
    assert np.abs(actual - expected).mean() < 30
    assert all(p.lower_mw < p.expected_mw < p.upper_mw for p in result.points)


def test_late_demand_uses_the_model_for_that_delay_then_stops(system):
    later = system.now + timedelta(hours=2)
    result = system.forecast(later)
    assert result.points[0].gap == 3
    assert result.issue_hour - result.data_through == timedelta(hours=2)
    with pytest.raises(ForecastUnavailable, match="more than 3 hours behind"):
        system.forecast(system.now + timedelta(hours=4))


def test_missing_weather_switches_model_instead_of_guessing(system):
    system.weather = WeatherStore(system.telemetry.session_factory)
    system.weather.grid = lambda lead, start, hours, since: empty_weather(hours)
    result = system.forecast(system.now)
    assert not result.weather_used
    assert len(result.points) == 25


def test_weather_from_an_old_download_is_not_used(system):
    assert system.forecast(system.now).weather_used
    with system.telemetry.session_factory.begin() as session:
        session.execute(update(PointWeather).values(downloaded_at=system.now - timedelta(hours=13)))
    assert not system.forecast(system.now).weather_used


def test_rollback_replaces_the_forecast_on_screen(system, bundle):
    later = replace(bundle, version="20260512T060000Z")
    assert system.save(system.forecast(system.now))
    system.registry.save(later)
    system.registry.activate(later.version)
    assert system.save(system.forecast(system.now))
    assert system.registry.rollback() == bundle.version
    assert system.save(system.forecast(system.now))
    assert system.latest()[0].model_version == bundle.version


def test_a_model_from_simulated_readings_never_forecasts_real_demand(system, bundle):
    name = "20260513T060000Z"
    system.registry.save(replace(bundle, version=name, simulated=True))
    system.registry.activate(name)
    with pytest.raises(NoModel, match="simulated"):
        system.forecast(system.now)
    runner = ForecastRunner(system, lambda: system.now)
    assert runner.training_due()


def test_forecasts_are_stored_once_and_scored(system, frame):
    result = system.forecast(system.now)
    assert system.save(result, system.now)
    assert not system.save(result, system.now)
    stored, created = system.latest()
    assert stored == result
    assert created == system.now
    system.telemetry.import_hours(
        DEMAND, {frame.hour(i): float(frame.demand[i]) for i in range(len(frame) - 25, len(frame))},
        "test",
    )
    rows = system.accuracy(result.issue_hour, result.issue_hour + timedelta(hours=25))
    assert [row["horizon_hours"] for row in rows] == list(range(25))
    assert all(row["forecasts"] == 1 for row in rows)


# -- background work -------------------------------------------------------


def test_runner_survives_missing_weather_and_reports_it(system):
    now = [system.now]
    calls = []

    def fetch():
        calls.append(now[0])
        raise weather.WeatherUnavailable("Weather forecasts could not be downloaded")

    runner = ForecastRunner(system, lambda: now[0], fetch)
    runner._forecast_step()
    assert runner.health.weather_problem
    assert runner.health.forecast_problem is None
    assert system.latest() is not None
    now[0] += timedelta(minutes=1)
    runner._forecast_step()
    assert len(calls) == 1  # waits before retrying
    now[0] += timedelta(minutes=5)
    runner._forecast_step()
    assert len(calls) == 2
    now[0] += timedelta(hours=6)
    runner._forecast_step()
    assert "hours behind" in runner.health.forecast_problem


def test_training_runs_when_there_is_no_model_and_then_weekly(system, tmp_path, monkeypatch):
    now = [datetime(2026, 5, 11, 15)]
    runner = ForecastRunner(system, lambda: now[0])
    assert not runner.training_due()  # trained the same day
    now[0] = datetime(2026, 5, 19, 15)
    assert not runner.training_due()  # overdue, but not at a quiet hour
    now[0] = datetime(2026, 5, 19, 6)  # 2 am in Trinidad
    assert runner.training_due()

    system.registry = ModelRegistry(tmp_path / "empty")
    assert runner.training_due()

    def refuse(*args):
        raise training.NotEnoughHistory("At least eleven weeks of hourly demand are needed")

    runner.train = refuse
    runner.train_now()
    assert "eleven weeks" in runner.health.training_problem
    assert not runner.training_due()  # does not retry every minute
    monkeypatch.setattr(ForecastService, "simulated", True)
    assert runner.training_due()  # the data changed kind, so do not wait


def test_retraining_records_its_evidence(system, frame, monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(retraining, "training_frame", lambda *args: replace(frame))
    monkeypatch.setattr(
        retraining, "train", lambda f, version: replace(make_small(system), version=version)
    )
    now = datetime(2026, 5, 12, 6)
    result = retraining.retrain(
        system.telemetry,
        system.weather,
        system.registry,
        now,
        fetch=lambda start, end: calls.append((start, end)) or [],
    )
    assert calls[0][0] == frame.start.date()
    assert all((end - start).days <= 92 for start, end in calls)
    saved = system.registry.load(result["version"])
    assert "Too soon" in saved.notes["comparison"]["reason"]
    assert saved.notes["weights"]["source"] == "hand_set"
    active = system.registry.active().version
    assert active == (result["version"] if result["promoted"] else "20260511T060000Z")


def make_small(system):
    active = system.registry.active()
    return replace(active, fits={k: replace(v, model=None, method="usual") for k, v in active.fits.items()})


def test_weather_store_averages_models_and_updates(system):
    hour = datetime(2026, 8, 1)
    row = {"point_id": POINTS[0].id, "lead": DAY1, "valid_hour": hour}
    values = dict.fromkeys(weather.COLUMNS, 10.0)
    system.weather.save([{**row, "model": m, **values} for m in MODELS])
    system.weather.save([{**row, "model": MODELS[0], **values, "temperature_c": 20.0}])
    grid = system.weather.grid(DAY1, hour, 1)
    assert grid["temperature_c"][0, 0] == 15.0
    assert np.isnan(grid["temperature_c"][1, 0])
    assert system.weather.covered_through(DAY1) == hour


def test_history_from_exports_is_tested_one_hour_further_back(frame):
    blocks = training.recent_blocks(frame)
    assert training.tested_gap(frame, 1, blocks) == 1
    exported = replace(frame, blurred=np.ones(len(frame), bool))
    assert training.tested_gap(exported, 1, blocks) == 2
    assert exported.before(500).blurred.sum() == 500
    # Old exports do not matter once the tested weeks were collected live.
    exported.blurred[blocks[0][0] :] = False
    assert training.tested_gap(exported, 1, blocks) == 1


def test_export_windows_cannot_flatter_the_forecast():
    """Demand that is pure chance from hour to hour must not look predictable."""

    frame = make_frame()
    minutes = np.random.default_rng(3).normal(0, 60, len(frame) * 60)
    noise = np.convolve(minutes, np.ones(70) / 70, "same")  # what the windows average
    blurred = frame.demand + noise.reshape(-1, 60).mean(1)
    exported = replace(frame, demand=blurred, blurred=np.ones(len(frame), bool))
    blocks = training.recent_blocks(exported, folds=1)
    errors = {
        gap: training.mae(trial.actual, trial.predicted)
        for gap in (1, 2)
        for trial in [training.test_forward(exported, gap, blocks, with_weather=True, full=False)]
    }
    fitted = training._fit_gap(exported, 1, blocks, False)
    assert errors[2] > errors[1]
    assert fitted.metrics["model"] > errors[1]


def test_a_good_model_is_never_replaced_by_a_worse_rule(frame, monkeypatch):
    """Last week can be hard to beat, but it is not what would be used instead."""

    actual = np.full(200, 1000.0)
    trial = training.test_forward(frame, 3, training.recent_blocks(frame, folds=1),
                                  with_weather=False, full=False)
    made = replace(trial, actual=actual, predicted=actual + 1.5, simple=actual + 7,
                   last_week=actual + 1.5, index=np.arange(200))
    monkeypatch.setattr(training, "test_forward", lambda *_, **__: made)
    fit = training._fit_gap(frame, 3, training.recent_blocks(frame, folds=1), False)
    assert fit.method == "model"
