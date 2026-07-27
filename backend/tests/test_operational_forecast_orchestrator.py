from datetime import datetime, timedelta
from types import SimpleNamespace

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.models.demand_forecast import ScadaReplayForecastResult
from app.models.scada import ScadaGridSnapshot
from app.schemas.live_scada_experiment import FrozenModelMetadata
from app.services.operational_forecast_orchestrator import (
    OperationalForecastOrchestrator,
    _risk_horizon,
)
from app.services.scada_replay_forecast_service import (
    ScadaReplayForecastRefreshResult,
)


def test_generation_need_rises_when_current_tra_falls():
    forecast = SimpleNamespace(
        horizon_hours=1,
        forecast_timestamp=datetime(2026, 6, 20, 3),
        forecast_demand_mw=1100.0,
        forecast_uncertainty_mw=25.0,
    )

    high_tra = _risk_horizon(forecast, 1250.0)
    low_tra = _risk_horizon(forecast, 1120.0)

    assert high_tra.generation_need_probability < low_tra.generation_need_probability
    assert high_tra.current_tra_held_mw == 1250.0
    assert low_tra.current_tra_held_mw == 1120.0


def test_orchestrator_returns_one_complete_auditable_issue(
    monkeypatch,
    tmp_path,
):
    engine = create_engine(f"sqlite:///{tmp_path / 'orchestrator.db'}")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    issue_time = datetime(2026, 7, 23, 13)
    observed_at = issue_time - timedelta(hours=1)
    with session_factory() as session:
        session.add(
            ScadaGridSnapshot(
                timestamp=observed_at,
                available_at=issue_time,
                current_demand_mw=1100.0,
                temperature_c=29.0,
                spinning_reserve_mw=90.0,
                available_capacity_mw=1400.0,
                online_capacity_mw=1280.0,
                reserve_margin_mw=300.0,
                reserve_margin_percent=27.27,
                online_spare_mw=180.0,
                quality_status="GOOD",
                missing_fields="",
                source="batch.csv",
            )
        )
        for horizon in range(1, 7):
            session.add(
                ScadaReplayForecastResult(
                    source_cursor_at=issue_time,
                    feature_timestamp=issue_time,
                    forecast_timestamp=issue_time + timedelta(hours=horizon),
                    horizon_hours=horizon,
                    forecast_demand_mw=1120.0 + 10.0 * horizon,
                    forecast_uncertainty_mw=20.0,
                    model_name="Frozen ensemble",
                    model_version="demand-forecast-v5.0",
                    baseline_name="release-gated",
                    baseline_forecast_mw=1110.0 + 10.0 * horizon,
                    quality_status="FROZEN_MODEL_INFERENCE",
                    mae=10.0,
                    rmse=12.0,
                    mape=1.0,
                    residual_std=12.0,
                    baseline_mae=15.0,
                    ml_beats_baseline=True,
                    feature_profile="demand_weather_grid_state_v5",
                    validation_status="RELEASED",
                    training_span_hours=5000,
                    train_row_count=4000,
                    test_row_count=1000,
                    candidate_metrics=(
                        '{"artifact_hash":"artifact-hash",'
                        '"data_mode":"BATCH_SCADA_EXPORT",'
                        '"feature_fingerprint":"feature-hash",'
                        '"weather_source":"Open-Meteo",'
                        '"weather_issued_at":"2026-07-23T12:00:00"}'
                    ),
                    training_start_at=datetime(2025, 10, 1),
                    training_end_at=datetime(2026, 5, 31, 23),
                    training_rows=5000,
                    generated_at=datetime(2026, 7, 23, 13),
                )
            )
        session.commit()

    metadata = FrozenModelMetadata(
        status="READY",
        model_name="Frozen ensemble",
        model_version="demand-forecast-v5.0",
        feature_profile="demand_weather_grid_state_v5",
        artifact_hash="artifact-hash",
        training_start_at=datetime(2025, 10, 1),
        training_end_at=datetime(2026, 5, 31, 23),
    )

    class FakeFrozenService:
        def __init__(self, _artifact_path):
            pass

        def metadata(self):
            return metadata

    class FakeRefreshService:
        def __init__(self, session_factory):
            assert session_factory is not None

        def refresh(self, requested, *, source_provider, data_mode):
            assert requested == issue_time
            assert source_provider == "CSV_TREND_EXPORT"
            assert data_mode == "BATCH_SCADA_EXPORT"
            return ScadaReplayForecastRefreshResult(
                source_cursor_at=requested,
                rows_stored=6,
                source_snapshots=100,
                training_rows=5000,
                status="READY",
            )

    monkeypatch.setattr(
        "app.services.operational_forecast_orchestrator."
        "FrozenSnapshotModelService",
        FakeFrozenService,
    )
    monkeypatch.setattr(
        "app.services.operational_forecast_orchestrator."
        "ScadaReplayForecastService",
        FakeRefreshService,
    )

    result = OperationalForecastOrchestrator(
        session_factory=session_factory
    ).issue(
        issue_time,
        data_mode="BATCH_SCADA_EXPORT",
        source_provider="CSV_TREND_EXPORT",
    )

    assert result.status == "READY"
    assert result.issue_time == issue_time
    assert result.source_observation_time == observed_at
    assert result.source_available_at == issue_time
    assert result.artifact_hash == "artifact-hash"
    assert result.feature_fingerprint == "feature-hash"
    assert result.weather_sources == ("Open-Meteo",)
    assert result.weather_issued_through == datetime(2026, 7, 23, 12)
    assert result.source_quality_status == "GOOD"
    assert [item.horizon_hours for item in result.horizons] == [1, 2, 3, 4, 5, 6]
    assert all(item.current_tra_held_mw == 1280.0 for item in result.horizons)
