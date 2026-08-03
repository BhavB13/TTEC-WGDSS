from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.models.demand_forecast import DemandForecastResult
from app.models.demand_forecast import ForecastTrainingRow
from app.models.scada import ScadaImportRun, ScadaRawMeasurement
from app.services.frozen_model_artifact_service import FrozenModelArtifactService


def _release(horizon: int, generated_at: datetime, value: float) -> DemandForecastResult:
    return DemandForecastResult(
        forecast_timestamp=generated_at + timedelta(hours=horizon),
        generated_at=generated_at,
        horizon_hours=horizon,
        forecast_demand_mw=value,
        forecast_uncertainty_mw=20.0,
        model_name="Ridge",
        model_version="test",
        baseline_name="persistence",
        baseline_forecast_mw=value - 5.0,
        mae=10.0,
        rmse=12.0,
        mape=1.0,
        residual_std=12.0,
        ml_beats_baseline=True,
        quality_status="ML_ACTIVE",
        feature_profile="test",
        validation_status="PROTOTYPE",
        training_span_hours=100,
        train_row_count=80,
        test_row_count=20,
        candidate_metrics="{}",
    )


def test_artifact_export_selects_latest_release_per_horizon(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'artifact.db'}")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    older = datetime(2026, 7, 1, 10)
    newer = datetime(2026, 7, 2, 10)
    with session_factory() as session:
        session.add_all(
            [
                _release(1, older, 1000.0),
                _release(1, newer, 1100.0),
                _release(2, older, 1002.0),
                _release(2, newer, 1102.0),
            ]
        )
        session.commit()

    selected = FrozenModelArtifactService(
        session_factory=session_factory
    )._released_results()

    assert selected[1].generated_at == newer
    assert selected[1].forecast_demand_mw == 1100.0
    assert selected[2].generated_at == newer


def test_artifact_training_hashes_exclude_post_cutoff_imports(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'source-hashes.db'}")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    with session_factory() as session:
        training_run = ScadaImportRun(
            source_filename="training.csv",
            source_path="training.csv",
            source_hash="training-hash",
            row_count=1,
            import_status="IMPORTED",
        )
        june_run = ScadaImportRun(
            source_filename="june.csv",
            source_path="june.csv",
            source_hash="june-hash",
            row_count=1,
            import_status="IMPORTED",
        )
        session.add_all([training_run, june_run])
        session.flush()
        session.add_all(
            [
                _measurement(
                    training_run.id,
                    "training.csv",
                    datetime(2026, 5, 31, 22),
                    "training-record",
                ),
                _measurement(
                    june_run.id,
                    "june.csv",
                    datetime(2026, 6, 1, 1),
                    "june-record",
                ),
            ]
        )
        session.commit()

    hashes = FrozenModelArtifactService(
        session_factory=session_factory
    )._training_source_hashes()

    assert hashes == ["training-hash"]


def test_export_refuses_baseline_that_needs_reference_history(tmp_path, monkeypatch):
    row = ForecastTrainingRow(
        feature_timestamp=datetime(2026, 5, 1, 10),
        horizon_hours=1,
        target_timestamp=datetime(2026, 5, 1, 11),
        target_demand_mw=1000.0,
        current_demand_mw=990.0,
        hour_of_day=10,
        day_of_week=0,
        source_quality_status="GOOD",
    )
    result = _release(1, datetime(2026, 6, 1), 1000.0)
    result.model_name = "similar_periods"
    result.baseline_name = "similar_periods"
    result.quality_status = "BASELINE_ACTIVE"
    result.ml_beats_baseline = False
    service = FrozenModelArtifactService()
    monkeypatch.setattr(service, "_training_rows", lambda: [row])
    monkeypatch.setattr(service, "_released_results", lambda: {1: result})

    with pytest.raises(ValueError, match="cannot be reproduced from a single ForecastTrainingRow"):
        service.export(tmp_path / "refused.joblib")


def _measurement(
    import_run_id: int,
    filename: str,
    start_time: datetime,
    record_hash: str,
) -> ScadaRawMeasurement:
    return ScadaRawMeasurement(
        import_run_id=import_run_id,
        pen_index=1,
        tag_name="PTL132 GENERATION TOTALS",
        start_time=start_time,
        end_time=start_time + timedelta(hours=1),
        avg_value=1000.0,
        quality="Good",
        normalized_quality="good",
        source_filename=filename,
        record_hash=record_hash,
    )
