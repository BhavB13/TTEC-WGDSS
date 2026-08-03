from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.models.demand_forecast import ForecastTrainingRow
from app.models.forecast import Forecast
from app.models.scada import ScadaGridSnapshot
from app.models.weather import Weather
from app.services.as_of_forecast_feature_service import AsOfForecastFeatureService
from app.services.forecast_dataset_service import ForecastDatasetService


def _session_factory(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


def _ts(hour: int) -> datetime:
    return datetime(2026, 6, 30, hour)


def _seed_snapshots(session_factory, hours: range = range(0, 8)) -> None:
    with session_factory() as session:
        for hour in hours:
            demand = 800 + hour * 10
            session.add(
                ScadaGridSnapshot(
                    timestamp=_ts(hour),
                    current_demand_mw=demand,
                    temperature_c=27 + hour * 0.1,
                    spinning_reserve_mw=150,
                    available_capacity_mw=1200,
                    online_capacity_mw=950,
                    reserve_margin_mw=1200 - demand,
                    reserve_margin_percent=(1200 - demand) / demand * 100,
                    online_spare_mw=950 - demand,
                    quality_status="GOOD",
                    missing_fields="",
                    source="test",
                )
            )
        session.commit()


def _seed_weather_and_forecast(session_factory, hours: range = range(0, 8)) -> None:
    with session_factory() as session:
        for hour in hours:
            session.add(
                Weather(
                    timestamp=_ts(hour),
                    temperature_c=28 + hour * 0.2,
                    humidity_percent=70 + hour,
                    wind_speed_kph=12 + hour,
                    wind_direction_deg=90,
                    pressure_hpa=1012,
                    precipitation_mm=0.1,
                    rainfall_mm_hr=0.2 + hour * 0.1,
                    cloud_cover_percent=40 + hour,
                    weather_condition="Cloudy",
                    heat_index_c=29,
                    rain_severity="LIGHT",
                    provider_name="TestWeather",
                )
            )
            session.add(
                Forecast(
                    forecast_timestamp=_ts(hour),
                    temperature_c=29 + hour * 0.25,
                    humidity_percent=75,
                    rainfall_mm_hr=0.3 + hour * 0.1,
                    cloud_cover_percent=50 + hour,
                    wind_speed_kph=14,
                    wind_direction_deg=100,
                    precipitation_probability_percent=60,
                    precipitation_mm=0.4,
                    weather_condition="Forecast",
                    heat_index_c=30,
                    rain_severity="LIGHT",
                    confidence_score=0.8,
                    provider_name="TestForecast",
                    created_at=_ts(0) - timedelta(hours=1),
                )
            )
        session.commit()


def test_forecast_dataset_builds_rows_without_future_leakage(tmp_path):
    session_factory = _session_factory(tmp_path)
    _seed_snapshots(session_factory)
    _seed_weather_and_forecast(session_factory)

    result = ForecastDatasetService(session_factory=session_factory).build_training_rows()

    assert result.rows_created == 27
    assert result.source_snapshots == 8
    with session_factory() as session:
        row = session.scalar(
            select(ForecastTrainingRow).where(
                ForecastTrainingRow.feature_timestamp == _ts(2),
                ForecastTrainingRow.horizon_hours == 1,
            )
        )

    assert row is not None
    assert row.target_timestamp == _ts(3)
    assert row.feature_observation_time == _ts(2)
    assert row.feature_available_at == _ts(2)
    assert row.target_observation_time == _ts(3)
    assert row.target_available_at == _ts(3)
    assert row.current_demand_mw == 820
    assert row.target_demand_mw == 830
    assert row.lag_1h_demand_mw == 810
    assert row.lag_2h_demand_mw == 800
    assert row.rolling_3h_demand_mw == 810
    assert row.rolling_12h_demand_mw == 810
    assert row.rolling_168h_demand_mw == 810
    assert row.lag_48h_demand_mw is None
    assert row.lag_168h_demand_mw is None
    assert row.same_hour_7d_average_mw is None
    assert row.demand_volatility_6h_mw == round((200 / 3) ** 0.5, 4)
    assert row.hour_of_day == 2
    assert row.day_of_week == 1
    assert row.temperature_c == 27.2
    assert row.scada_temperature_c == 27.2
    assert row.humidity_percent == 72
    assert row.forecast_temperature_c == 29.75
    assert row.forecast_humidity_percent == 75
    assert round(row.forecast_rainfall_mm_hr, 4) == 0.6
    assert row.forecast_cloud_cover_percent == 53
    assert row.forecast_wind_speed_kmh == 14
    assert row.forecast_precipitation_probability_percent == 60
    assert row.pressure_hpa == 1012
    assert row.spinning_reserve_mw == 150
    assert row.available_capacity_mw == 1200
    assert row.online_capacity_mw == 950
    assert row.reserve_margin_mw == 380
    assert row.online_spare_mw == 130
    assert row.source_quality_status == "GOOD"


def test_future_grid_mutation_cannot_change_as_of_inference_features(tmp_path):
    session_factory = _session_factory(tmp_path)
    _seed_snapshots(session_factory)
    _seed_weather_and_forecast(session_factory)
    issue_time = _ts(3)
    service = AsOfForecastFeatureService(session_factory=session_factory)

    before = service.build(
        issue_time,
        source_provider="LEAKAGE_AUDIT",
        data_mode="HISTORICAL_REPLAY",
        include_training_rows=False,
        required_horizons=(1, 2, 3),
        require_weather=False,
    )
    with session_factory() as session:
        future_rows = list(
            session.scalars(
                select(ScadaGridSnapshot).where(
                    ScadaGridSnapshot.timestamp > issue_time
                )
            )
        )
        for row in future_rows:
            row.current_demand_mw += 5000.0
            row.online_capacity_mw += 5000.0
            row.available_capacity_mw += 5000.0
        session.commit()

    after = service.build(
        issue_time,
        source_provider="LEAKAGE_AUDIT",
        data_mode="HISTORICAL_REPLAY",
        include_training_rows=False,
        required_horizons=(1, 2, 3),
        require_weather=False,
    )

    assert before.diagnostics.feature_fingerprint == (
        after.diagnostics.feature_fingerprint
    )
    assert {
        horizon: row.current_demand_mw
        for horizon, row in before.inference_rows.items()
    } == {
        horizon: row.current_demand_mw
        for horizon, row in after.inference_rows.items()
    }


def test_forecast_dataset_uses_requested_horizons_and_replaces_rows(tmp_path):
    session_factory = _session_factory(tmp_path)
    _seed_snapshots(session_factory)
    _seed_weather_and_forecast(session_factory)
    service = ForecastDatasetService(session_factory=session_factory)

    first = service.build_training_rows(horizons_hours=(1,))
    second = service.build_training_rows(horizons_hours=(1,))

    assert first.rows_created == 7
    assert second.rows_created == 7
    with session_factory() as session:
        assert session.scalar(select(func.count(ForecastTrainingRow.id))) == 7


def test_target_relative_history_uses_forecast_hour_without_future_leakage(
    tmp_path,
):
    session_factory = _session_factory(tmp_path)
    start = datetime(2026, 6, 1)
    with session_factory() as session:
        for offset in range(32):
            timestamp = start + timedelta(hours=offset)
            demand = 800.0 + offset
            session.add(
                ScadaGridSnapshot(
                    timestamp=timestamp,
                    available_at=timestamp,
                    current_demand_mw=demand,
                    temperature_c=28.0,
                    spinning_reserve_mw=150.0,
                    available_capacity_mw=1300.0,
                    online_capacity_mw=1200.0,
                    reserve_margin_mw=1300.0 - demand,
                    reserve_margin_percent=(1300.0 - demand) / demand * 100.0,
                    online_spare_mw=1200.0 - demand,
                    quality_status="GOOD",
                    missing_fields="",
                    source="target-relative-test",
                )
            )
        session.commit()

    ForecastDatasetService(session_factory=session_factory).build_training_rows(
        horizons_hours=(6,)
    )

    with session_factory() as session:
        row = session.scalar(
            select(ForecastTrainingRow).where(
                ForecastTrainingRow.feature_timestamp
                == start + timedelta(hours=24),
                ForecastTrainingRow.horizon_hours == 6,
            )
        )

    assert row is not None
    assert row.lag_24h_demand_mw == 800.0
    assert row.target_lag_24h_demand_mw == 806.0
    assert row.target_same_hour_7d_average_mw == 806.0


def test_forecast_dataset_uses_past_only_weather_baseline_when_issued_forecast_missing(
    tmp_path,
):
    session_factory = _session_factory(tmp_path)
    _seed_snapshots(session_factory, range(0, 3))
    _seed_weather_and_forecast(session_factory, range(0, 2))

    result = ForecastDatasetService(session_factory=session_factory).build_training_rows(
        horizons_hours=(1,)
    )

    assert result.rows_created == 2
    with session_factory() as session:
        rows = session.scalars(
            select(ForecastTrainingRow).order_by(ForecastTrainingRow.feature_timestamp)
        ).all()

    assert rows[0].source_quality_status == "GOOD"
    assert rows[1].source_quality_status == "WEATHER_BASELINE"
    assert rows[1].humidity_percent == 71
    assert rows[1].forecast_temperature_c == 28.1
    assert (
        rows[1].forecast_weather_source
        == "Historical Weather Baseline (past observations only)"
    )
    assert rows[1].forecast_weather_issued_at == _ts(1)


def test_historical_weather_baseline_never_reads_observation_after_feature_time(
    tmp_path,
):
    session_factory = _session_factory(tmp_path)
    _seed_snapshots(session_factory, range(0, 4))
    _seed_weather_and_forecast(session_factory, range(0, 2))
    with session_factory() as session:
        session.add(
            Weather(
                timestamp=_ts(3),
                temperature_c=99,
                humidity_percent=99,
                wind_speed_kph=99,
                wind_direction_deg=90,
                pressure_hpa=999,
                precipitation_mm=99,
                rainfall_mm_hr=99,
                cloud_cover_percent=99,
                weather_condition="Future observation",
                heat_index_c=99,
                rain_severity="SEVERE",
                provider_name="FutureWeather",
            )
        )
        session.commit()

    ForecastDatasetService(session_factory=session_factory).build_training_rows(
        horizons_hours=(1,)
    )

    with session_factory() as session:
        row = session.scalar(
            select(ForecastTrainingRow).where(
                ForecastTrainingRow.feature_timestamp == _ts(2),
                ForecastTrainingRow.horizon_hours == 1,
            )
        )
    assert row is not None
    assert row.forecast_temperature_c < 40
    assert row.forecast_rainfall_mm_hr < 10
    assert row.forecast_weather_issued_at == _ts(2)


def test_forecast_dataset_rejects_forecasts_created_after_feature_time(tmp_path):
    session_factory = _session_factory(tmp_path)
    _seed_snapshots(session_factory, range(0, 3))
    _seed_weather_and_forecast(session_factory, range(0, 3))
    with session_factory() as session:
        session.add(
            Forecast(
                forecast_timestamp=_ts(2),
                temperature_c=99,
                humidity_percent=75,
                rainfall_mm_hr=0.3,
                cloud_cover_percent=50,
                wind_speed_kph=14,
                wind_direction_deg=100,
                precipitation_probability_percent=60,
                precipitation_mm=0.4,
                weather_condition="Future revision",
                heat_index_c=30,
                rain_severity="LIGHT",
                confidence_score=0.8,
                provider_name="TestForecast",
                created_at=_ts(2),
            )
        )
        session.commit()

    ForecastDatasetService(session_factory=session_factory).build_training_rows(
        horizons_hours=(1,)
    )

    with session_factory() as session:
        row = session.scalar(
            select(ForecastTrainingRow).where(
                ForecastTrainingRow.feature_timestamp == _ts(1),
                ForecastTrainingRow.horizon_hours == 1,
            )
        )

    assert row is not None
    assert row.forecast_temperature_c == 29.5


def test_forecast_availability_normalizes_utc_issuance_to_trinidad_time():
    target = _ts(2)
    available = Forecast(
        forecast_timestamp=target,
        temperature_c=30,
        humidity_percent=75,
        rainfall_mm_hr=0,
        cloud_cover_percent=40,
        wind_speed_kph=12,
        wind_direction_deg=90,
        precipitation_probability_percent=10,
        weather_condition="Available",
        heat_index_c=31,
        rain_severity="DRY",
        confidence_score=0.8,
        provider_name="Archived run",
        created_at=datetime(2026, 6, 30, 4, 30, tzinfo=timezone.utc),
    )
    future_revision = Forecast(
        forecast_timestamp=target,
        temperature_c=99,
        humidity_percent=75,
        rainfall_mm_hr=0,
        cloud_cover_percent=40,
        wind_speed_kph=12,
        wind_direction_deg=90,
        precipitation_probability_percent=10,
        weather_condition="Future",
        heat_index_c=31,
        rain_severity="DRY",
        confidence_score=0.8,
        provider_name="Archived run",
        created_at=datetime(2026, 6, 30, 5, 30, tzinfo=timezone.utc),
    )

    selected = ForecastDatasetService._forecast_available_at(
        [available, future_revision],
        _ts(1),
    )

    assert selected is available


def test_forecast_dataset_marks_bad_target_snapshot_degraded(tmp_path):
    session_factory = _session_factory(tmp_path)
    _seed_snapshots(session_factory, range(0, 3))
    _seed_weather_and_forecast(session_factory, range(0, 3))
    with session_factory() as session:
        target = session.scalar(
            select(ScadaGridSnapshot).where(ScadaGridSnapshot.timestamp == _ts(2))
        )
        assert target is not None
        target.quality_status = "BAD"
        session.commit()

    ForecastDatasetService(session_factory=session_factory).build_training_rows(
        horizons_hours=(1,)
    )

    with session_factory() as session:
        row = session.scalar(
            select(ForecastTrainingRow).where(
                ForecastTrainingRow.feature_timestamp == _ts(1),
                ForecastTrainingRow.horizon_hours == 1,
            )
        )

    assert row is not None
    assert row.source_quality_status == "SCADA_DEGRADED"


def test_conditional_scada_does_not_hide_missing_current_weather(tmp_path):
    session_factory = _session_factory(tmp_path)
    _seed_snapshots(session_factory, range(0, 3))
    with session_factory() as session:
        for snapshot in session.scalars(select(ScadaGridSnapshot)):
            snapshot.quality_status = "USABLE_WITH_WARNING"
        session.commit()

    ForecastDatasetService(session_factory=session_factory).build_training_rows(
        horizons_hours=(1,)
    )

    with session_factory() as session:
        rows = list(session.scalars(select(ForecastTrainingRow)))
    assert rows
    assert all(
        row.source_quality_status == "SCADA_ACCEPTED_WEATHER_DEGRADED"
        for row in rows
    )


def test_forecast_dataset_builds_future_inference_from_latest_snapshot(tmp_path):
    session_factory = _session_factory(tmp_path)
    _seed_snapshots(session_factory, range(0, 8))
    _seed_weather_and_forecast(session_factory, range(0, 10))

    rows = ForecastDatasetService(
        session_factory=session_factory
    ).build_inference_rows(horizons_hours=(1, 2), as_of=_ts(7))

    assert set(rows) == {1, 2}
    assert rows[1].feature_timestamp == _ts(7)
    assert rows[1].target_timestamp == _ts(8)
    assert rows[1].current_demand_mw == 870
    assert rows[1].target_demand_mw == 870
    assert rows[1].lag_1h_demand_mw == 860
    assert rows[1].forecast_temperature_c == 31
    assert rows[1].forecast_humidity_percent == 75
    assert rows[1].forecast_wind_speed_kmh == 14
    assert rows[1].forecast_precipitation_probability_percent == 60
    assert rows[1].source_quality_status == "GOOD"
    assert rows[2].target_timestamp == _ts(9)


def test_cutoff_inference_matches_the_unbounded_collection_build(tmp_path):
    """The bounded query is a transport optimization, not a feature change."""
    session_factory = _session_factory(tmp_path)
    _seed_snapshots(session_factory, range(0, 8))
    _seed_weather_and_forecast(session_factory, range(0, 10))
    service = ForecastDatasetService(session_factory=session_factory)
    cutoff = _ts(7)

    snapshots, weather_by_hour, forecasts_by_hour = (
        service._load_inference_collections()
    )
    unbounded = service._inference_rows_from_collections(
        snapshots=snapshots,
        weather_by_hour=weather_by_hour,
        forecasts_by_hour=forecasts_by_hour,
        horizons_hours=(1, 2),
        available_at=cutoff,
    )
    bounded = service.build_inference_rows(horizons_hours=(1, 2), as_of=cutoff)

    for horizon in (1, 2):
        assert {
            column.name: getattr(bounded[horizon], column.name)
            for column in ForecastTrainingRow.__table__.columns
            if column.name not in {"id", "created_at"}
        } == {
            column.name: getattr(unbounded[horizon], column.name)
            for column in ForecastTrainingRow.__table__.columns
            if column.name not in {"id", "created_at"}
        }


def test_forecast_dataset_batches_independent_as_of_boundaries(tmp_path):
    session_factory = _session_factory(tmp_path)
    _seed_snapshots(session_factory, range(0, 8))
    _seed_weather_and_forecast(session_factory, range(0, 10))

    batches = ForecastDatasetService(
        session_factory=session_factory
    ).build_inference_rows_for_cutoffs(
        [_ts(5), _ts(7)],
        horizons_hours=(1,),
    )

    assert set(batches) == {_ts(5), _ts(7)}
    assert batches[_ts(5)][1].feature_timestamp == _ts(5)
    assert batches[_ts(5)][1].target_timestamp == _ts(6)
    assert batches[_ts(5)][1].current_demand_mw == 850
    assert batches[_ts(7)][1].feature_timestamp == _ts(7)
    assert batches[_ts(7)][1].target_timestamp == _ts(8)
    assert batches[_ts(7)][1].current_demand_mw == 870


def test_forecast_dataset_refuses_inference_from_bad_latest_scada(tmp_path):
    session_factory = _session_factory(tmp_path)
    _seed_snapshots(session_factory, range(0, 3))
    with session_factory() as session:
        latest = session.scalar(
            select(ScadaGridSnapshot).order_by(ScadaGridSnapshot.timestamp.desc())
        )
        assert latest is not None
        latest.quality_status = "BAD"
        session.commit()

    rows = ForecastDatasetService(
        session_factory=session_factory
    ).build_inference_rows(horizons_hours=(1,))

    assert rows == {}


def test_replay_evaluation_uses_only_completed_intervals_at_cutoff(tmp_path):
    session_factory = _session_factory(tmp_path)
    _seed_snapshots(session_factory, range(0, 8))
    _seed_weather_and_forecast(session_factory, range(0, 10))
    with session_factory() as session:
        snapshots = list(
            session.scalars(
                select(ScadaGridSnapshot).order_by(ScadaGridSnapshot.timestamp)
            )
        )
        for snapshot in snapshots:
            snapshot.available_at = snapshot.timestamp + timedelta(hours=1)
        snapshots[-1].current_demand_mw = 9999
        session.commit()

    dataset = ForecastDatasetService(
        session_factory=session_factory
    ).build_evaluation_dataset(as_of=_ts(4) + timedelta(minutes=30))

    assert dataset.source_snapshots == 4
    assert dataset.inference_rows[1].feature_timestamp == _ts(4)
    assert dataset.inference_rows[1].current_demand_mw == 830
    assert all(row.target_timestamp <= _ts(4) for row in dataset.rows)
    assert all(row.current_demand_mw < 9999 for row in dataset.rows)


def test_replay_waits_until_irregular_interval_is_available_and_issue_hour_is_safe(
    tmp_path,
):
    session_factory = _session_factory(tmp_path)
    _seed_snapshots(session_factory, range(8, 10))
    with session_factory() as session:
        snapshots = list(
            session.scalars(
                select(ScadaGridSnapshot).order_by(ScadaGridSnapshot.timestamp)
            )
        )
        snapshots[0].available_at = _ts(9) + timedelta(minutes=30)
        snapshots[1].available_at = _ts(10) + timedelta(minutes=30)
        session.commit()

    service = ForecastDatasetService(session_factory=session_factory)
    before_safe_issue = service.build_evaluation_dataset(
        as_of=_ts(9) + timedelta(minutes=45), horizons_hours=(1,)
    )
    at_safe_issue = service.build_evaluation_dataset(
        as_of=_ts(10), horizons_hours=(1,)
    )

    assert before_safe_issue.source_snapshots == 0
    assert at_safe_issue.source_snapshots == 1
    assert at_safe_issue.inference_rows[1].feature_timestamp == _ts(10)
    assert at_safe_issue.inference_rows[1].feature_observation_time == _ts(8)
    assert at_safe_issue.inference_rows[1].feature_available_at == _ts(9) + timedelta(
        minutes=30
    )


def test_feature_lags_exclude_snapshots_not_yet_available_at_issue_time(tmp_path):
    """A late-arriving bucket must not leak into a later row's feature lags.

    `available_at` can fall after a subsequent observation hour whenever one
    contributing field was delayed or backfilled. Keying feature lookups on
    observation hour alone would admit that value into the feature vector.
    """
    session_factory = _session_factory(tmp_path)
    _seed_snapshots(session_factory, range(0, 8))
    _seed_weather_and_forecast(session_factory, range(0, 8))

    with session_factory() as session:
        late = session.scalars(
            select(ScadaGridSnapshot).where(ScadaGridSnapshot.timestamp == _ts(5))
        ).one()
        # Hour 5 does not finalize until hour 9, well after the hour 6 issue.
        late.available_at = _ts(9)
        session.commit()

    dataset = ForecastDatasetService(
        session_factory=session_factory
    ).build_evaluation_dataset(as_of=_ts(20), horizons_hours=(1,))

    row = next(row for row in dataset.rows if row.feature_timestamp == _ts(6))

    # Hour 5 was not available at hour 6, so the 1h lag must be withheld.
    assert row.lag_1h_demand_mw is None
    # Hour 4 was available, so the 2h lag is still populated.
    assert row.lag_2h_demand_mw == 840


def test_inference_lags_exclude_snapshots_not_yet_available_at_cutoff(tmp_path):
    """The as-of inference path must gate feature lags on availability too.

    `_load_inference_collections` reads by timestamp range without an
    availability filter, so the lookup map has to be built from the
    availability-filtered snapshots rather than the full set.
    """
    session_factory = _session_factory(tmp_path)
    _seed_snapshots(session_factory, range(0, 8))
    _seed_weather_and_forecast(session_factory, range(0, 8))

    with session_factory() as session:
        late = session.scalars(
            select(ScadaGridSnapshot).where(ScadaGridSnapshot.timestamp == _ts(5))
        ).one()
        late.available_at = _ts(9)
        session.commit()

    rows = ForecastDatasetService(session_factory=session_factory).build_inference_rows(
        horizons_hours=(1,), as_of=_ts(6) + timedelta(minutes=30)
    )

    row = rows[1]
    assert row.feature_observation_time == _ts(6)
    # Hour 5 had not finalized by the hour 6 cutoff.
    assert row.lag_1h_demand_mw is None
    assert row.lag_2h_demand_mw == 840
