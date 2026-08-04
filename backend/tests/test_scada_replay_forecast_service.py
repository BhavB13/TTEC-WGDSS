from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.models.demand_forecast import ScadaReplayForecastResult
from app.schemas.live_scada_experiment import (
    ExperimentalForecastPoint,
    FrozenModelMetadata,
)
from app.services.scada_replay_forecast_service import ScadaReplayForecastService


def test_replay_refresh_persists_complete_frozen_issue_and_audit_metadata(
    monkeypatch,
    tmp_path,
):
    engine = create_engine(f"sqlite:///{tmp_path / 'replay-forecast.db'}")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    source_cursor = datetime(2026, 6, 15, 10)
    source_available_at = datetime(2026, 6, 15, 9, 47)
    captured: dict[str, object] = {}
    metadata = _metadata()

    class FakeDatasetService:
        def __init__(self, session_factory):
            captured["session_factory"] = session_factory

        def build(
            self,
            requested_cursor,
            *,
            source_provider,
            data_mode,
            include_training_rows,
        ):
            captured["source_cursor"] = requested_cursor
            captured["source_provider"] = source_provider
            captured["data_mode"] = data_mode
            captured["include_training_rows"] = include_training_rows
            return SimpleNamespace(
                training_rows=[],
                inference_rows={
                    horizon: SimpleNamespace(
                        feature_timestamp=requested_cursor,
                        forecast_weather_source="Open-Meteo archived forecast",
                        forecast_weather_issued_at=source_available_at,
                        source_quality_status="GOOD",
                    )
                    for horizon in range(1, 7)
                },
                diagnostics=SimpleNamespace(
                    status="READY",
                    warnings=(),
                    source_snapshot_count=346,
                    training_row_count=1200,
                    feature_fingerprint="feature-fingerprint",
                    data_mode=data_mode,
                    source_provider=source_provider,
                    latest_feature_available_at=source_available_at,
                ),
            )

    class FakeFrozenService:
        def __init__(self, artifact_path):
            captured["artifact_path"] = artifact_path

        def metadata(self):
            return metadata

        def predict_rows(self, inference_rows):
            captured["inference_horizons"] = sorted(inference_rows)
            return metadata, [
                _forecast(source_cursor, horizon) for horizon in range(1, 7)
            ]

    monkeypatch.setattr(
        "app.services.scada_replay_forecast_service.settings."
        "FROZEN_DEMAND_MODEL_ARTIFACT_PATH",
        "released-model.joblib",
    )
    monkeypatch.setattr(
        "app.services.scada_replay_forecast_service.AsOfForecastFeatureService",
        FakeDatasetService,
    )
    monkeypatch.setattr(
        "app.services.scada_replay_forecast_service.FrozenSnapshotModelService",
        FakeFrozenService,
    )

    service = ScadaReplayForecastService(session_factory=session_factory)
    refreshed = service.refresh(
        source_cursor,
        source_provider="BATCH_EXPORT",
        data_mode="BATCH_SCADA_EXPORT",
    )

    assert refreshed.status == "READY"
    assert refreshed.source_cursor_at == source_cursor
    assert refreshed.rows_stored == 6
    assert refreshed.source_snapshots == 346
    assert refreshed.training_rows == 1200
    assert captured == {
        "artifact_path": "released-model.joblib",
        "session_factory": session_factory,
        "source_cursor": source_cursor,
        "source_provider": "BATCH_EXPORT",
        "data_mode": "BATCH_SCADA_EXPORT",
        "include_training_rows": False,
        "inference_horizons": [1, 2, 3, 4, 5, 6],
    }

    with session_factory() as session:
        rows = list(
            session.scalars(
                select(ScadaReplayForecastResult).order_by(
                    ScadaReplayForecastResult.horizon_hours
                )
            )
        )
    assert [row.horizon_hours for row in rows] == [1, 2, 3, 4, 5, 6]
    assert all(row.feature_timestamp == source_cursor for row in rows)
    assert all(
        row.forecast_timestamp
        == source_cursor + timedelta(hours=row.horizon_hours)
        for row in rows
    )
    assert rows[0].mae == 8.0
    assert rows[0].rmse == 10.0
    assert rows[0].mape == 0.8
    assert rows[0].residual_std == 9.0
    assert rows[0].baseline_mae == 12.0
    assert rows[0].quality_status == "FROZEN_MODEL_INFERENCE"
    assert '"artifact_hash": "abc123"' in rows[0].candidate_metrics
    assert '"data_mode": "BATCH_SCADA_EXPORT"' in rows[0].candidate_metrics
    assert '"feature_fingerprint": "feature-fingerprint"' in rows[0].candidate_metrics
    assert '"source_available_at": "2026-06-15T09:47:00"' in rows[0].candidate_metrics

    utc_cursor = source_cursor.replace(tzinfo=timezone(timedelta(hours=-4))).astimezone(
        timezone.utc
    )
    stored = service.forecasts_for_source_cursor(utc_cursor)
    assert [row.horizon_hours for row in stored] == [1, 2, 3, 4, 5, 6]


def test_replay_refresh_fails_closed_without_frozen_artifact(
    monkeypatch,
    tmp_path,
):
    engine = create_engine(f"sqlite:///{tmp_path / 'missing-artifact.db'}")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)

    class FeatureBuilderMustNotRun:
        def __init__(self, *_args, **_kwargs):
            raise AssertionError("feature construction must not run without an artifact")

    monkeypatch.setattr(
        "app.services.scada_replay_forecast_service.settings."
        "FROZEN_DEMAND_MODEL_ARTIFACT_PATH",
        "",
    )
    monkeypatch.setattr(
        "app.services.scada_replay_forecast_service.settings."
        "LIVE_SCADA_MODEL_ARTIFACT_PATH",
        "",
    )
    monkeypatch.setattr(
        "app.services.scada_replay_forecast_service.AsOfForecastFeatureService",
        FeatureBuilderMustNotRun,
    )

    result = ScadaReplayForecastService(
        session_factory=session_factory
    ).refresh(datetime(2026, 6, 15, 10))

    assert result.status == "UNAVAILABLE"
    assert result.rows_stored == 0
    assert any("Frozen model unavailable" in warning for warning in result.warnings)
    with session_factory() as session:
        assert list(session.scalars(select(ScadaReplayForecastResult))) == []


def _metadata() -> FrozenModelMetadata:
    return FrozenModelMetadata(
        status="READY",
        model_name="Frozen test ensemble",
        model_version="demand-forecast-v5.0",
        feature_profile="demand_weather_grid_state_v5",
        artifact_hash="abc123",
        artifact_path="released-model.joblib",
        training_start_at=datetime(2025, 10, 1),
        training_end_at=datetime(2026, 5, 31, 23),
        training_row_count=1200,
        snapshot_used_for_training=False,
        preprocessing_refit=False,
    )


def _forecast(
    source_cursor: datetime,
    horizon: int,
) -> ExperimentalForecastPoint:
    return ExperimentalForecastPoint(
        horizon_hours=horizon,
        forecast_timestamp=source_cursor + timedelta(hours=horizon),
        forecast_demand_mw=1100.0 + horizon,
        uncertainty_mw=20.0 + horizon,
        lower_bound_mw=1060.0 + horizon,
        upper_bound_mw=1140.0 + horizon,
        model_name="Frozen test ensemble",
        model_version="demand-forecast-v5.0",
        status="MODEL_INFERENCE",
        input_quality="GOOD",
        validation_mae_mw=8.0,
        validation_rmse_mw=10.0,
        validation_mape_percent=0.8,
        validation_residual_std_mw=9.0,
        selection_evidence={
            "active": {"model": "Frozen test ensemble", "mae": 8.0},
            "baseline_persistence": {"model": "persistence", "mae": 12.0},
        },
        reasons=["Frozen artifact"],
    )
