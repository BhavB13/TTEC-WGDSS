from __future__ import annotations

from datetime import datetime
import hashlib
from pathlib import Path

import joblib
import pytest

from app.core.config import settings
from app.services.frozen_snapshot_model_service import (
    FROZEN_MODEL_UNPINNED_STATUS,
    FROZEN_MODEL_VALIDATION_STATUS,
    FrozenSnapshotModelService,
    frozen_artifact_validation_status,
)
from app.models.demand_forecast import ForecastTrainingRow
from app.services.demand_forecast_model_service import (
    FEATURE_COLUMNS,
    FEATURE_PROFILE,
    MODEL_VECTOR_FEATURE_NAMES,
    MODEL_VERSION,
    _ModelCandidate,
    _fit_feature_transform,
    _feature_vector,
)


class CanonicalPredictOnlyEstimator:
    def predict(self, rows):
        return [row[0] for row in rows]

    def fit(self, *_args, **_kwargs):  # pragma: no cover - must never run
        raise AssertionError("fit must not be called")


@pytest.fixture(autouse=True)
def _disable_deployment_pin_for_temporary_artifacts(monkeypatch):
    monkeypatch.setattr(settings, "FROZEN_DEMAND_MODEL_ARTIFACT_SHA256", "")


def _valid_v2_artifact(row: ForecastTrainingRow) -> dict[str, object]:
    transform = _fit_feature_transform([row])
    candidate = _ModelCandidate(
        candidate_id="test",
        model_name="Test",
        family="test",
        params={},
    )
    return {
        "schema_version": "wgdss-frozen-demand-model-v2",
        "model_name": "Canonical test",
        "model_version": MODEL_VERSION,
        "feature_profile": FEATURE_PROFILE,
        "training_start_at": "2025-10-01T00:00:00",
        "training_end_at": "2026-05-31T23:00:00",
        "training_row_count": 100,
        "training_source_hashes": ["training-hash"],
        "training_source_labels": ["October-May training source"],
        "snapshot_used_for_training": False,
        "feature_columns": list(FEATURE_COLUMNS),
        "feature_names": list(MODEL_VECTOR_FEATURE_NAMES),
        "feature_vector_length": len(MODEL_VECTOR_FEATURE_NAMES),
        "calendar_configuration": {
            "extra_holiday_dates": settings.FORECAST_EXTRA_HOLIDAY_DATES
        },
        "horizon_models": {
            horizon: {
                "estimator": CanonicalPredictOnlyEstimator(),
                "scaler": None,
                "transform": transform,
                "candidate": candidate,
                "validation_bias_mw": 0.0,
                "residual_std_mw": 10.0,
                "training_rows": [],
                "selection_evidence": {
                    "test": {"selected": True},
                    "baseline_persistence": {
                        "active_baseline": True,
                        "mae": 12.0,
                    },
                },
                "holdout_metrics": {
                    "mae": 8.0,
                    "rmse": 10.0,
                    "mape": 0.8,
                    "residual_std": 9.0,
                },
                "ml_beats_baseline": True,
                "selected_baseline_name": "persistence",
                "selected_baseline_mae": 12.0,
            }
            for horizon in range(1, 7)
        },
    }


def _valid_v3_baseline_artifact(row: ForecastTrainingRow) -> dict[str, object]:
    artifact = _valid_v2_artifact(row)
    artifact["schema_version"] = "wgdss-frozen-demand-model-v3"
    artifact["horizon_models"] = {
        horizon: {
            "entry_type": "baseline",
            "baseline_name": "seasonal_naive_weekly",
            "validation_bias_mw": 2.5,
            "calibration_residuals": [-4.0, 3.0, 5.0],
            "residual_std_mw": 10.0,
            "holdout_metrics": {
                "mae": 26.14,
                "rmse": 30.0,
                "mape": 2.0,
                "residual_std": 9.0,
            },
            "selection_evidence": {"baseline_seasonal_naive_weekly": {}},
            "ml_beats_baseline": False,
            "selected_baseline_name": "seasonal_naive_weekly",
        }
        for horizon in range(1, 7)
    }
    return artifact


def test_missing_artifact_fails_closed_without_refit(tmp_path: Path):
    service = FrozenSnapshotModelService(tmp_path / "missing.joblib")
    metadata, forecasts = service.predict_rows({})
    assert metadata.status == "NO_FROZEN_MODEL_ARTIFACT"
    assert metadata.preprocessing_refit is False
    assert forecasts == []


def test_v2_artifact_uses_frozen_transform_for_canonical_row(tmp_path: Path):
    row = ForecastTrainingRow(
        feature_timestamp=datetime(2026, 6, 1, 10),
        horizon_hours=1,
        target_timestamp=datetime(2026, 6, 1, 11),
        target_demand_mw=1010.0,
        current_demand_mw=1000.0,
        hour_of_day=10,
        day_of_week=0,
        source_quality_status="GOOD",
    )
    transform = _fit_feature_transform([row])
    expected = _feature_vector(row, transform)[0]
    path = tmp_path / "model-v2.joblib"
    joblib.dump(_valid_v2_artifact(row), path)

    metadata, forecasts = FrozenSnapshotModelService(path).predict_rows({1: row})

    assert metadata.status == "READY"
    assert forecasts[0].forecast_demand_mw == expected
    assert forecasts[0].forecast_timestamp == row.target_timestamp
    assert forecasts[0].validation_mae_mw == 8.0
    assert len(_feature_vector(row, transform)) == len(MODEL_VECTOR_FEATURE_NAMES)


def test_v3_baseline_horizon_round_trips_through_inference(tmp_path: Path):
    row = ForecastTrainingRow(
        feature_timestamp=datetime(2026, 6, 1, 10),
        horizon_hours=3,
        target_timestamp=datetime(2026, 6, 1, 13),
        target_demand_mw=1010.0,
        current_demand_mw=1000.0,
        target_lag_168h_demand_mw=990.0,
        lag_168h_demand_mw=980.0,
        hour_of_day=10,
        day_of_week=0,
        source_quality_status="GOOD",
    )
    path = tmp_path / "baseline-v3.joblib"
    joblib.dump(_valid_v3_baseline_artifact(row), path)

    metadata, forecasts = FrozenSnapshotModelService(path).predict_rows({3: row})

    assert metadata.status == "READY"
    assert forecasts[0].forecast_demand_mw == 992.5
    assert forecasts[0].validation_mae_mw == 26.14
    assert forecasts[0].model_name == "seasonal_naive_weekly"


def test_v2_artifact_vectorizes_independent_as_of_rows(tmp_path: Path):
    first = ForecastTrainingRow(
        feature_timestamp=datetime(2026, 6, 1, 10),
        horizon_hours=1,
        target_timestamp=datetime(2026, 6, 1, 11),
        target_demand_mw=1010,
        current_demand_mw=1000,
        hour_of_day=10,
        day_of_week=0,
        source_quality_status="GOOD",
    )
    second = ForecastTrainingRow(
        feature_timestamp=datetime(2026, 6, 1, 11),
        horizon_hours=1,
        target_timestamp=datetime(2026, 6, 1, 12),
        target_demand_mw=1020,
        current_demand_mw=1010,
        hour_of_day=11,
        day_of_week=0,
        source_quality_status="GOOD",
    )
    path = tmp_path / "batch-model-v2.joblib"
    joblib.dump(_valid_v2_artifact(first), path)

    metadata, forecasts = FrozenSnapshotModelService(path).predict_row_batches(
        {"10:00": first, "11:00": second}
    )

    assert metadata.status == "READY"
    assert set(forecasts) == {"10:00", "11:00"}
    assert forecasts["10:00"].forecast_timestamp == first.target_timestamp
    assert forecasts["11:00"].forecast_timestamp == second.target_timestamp


def test_v2_artifact_rejects_changed_feature_schema(tmp_path: Path):
    row = ForecastTrainingRow(
        feature_timestamp=datetime(2026, 6, 1, 10),
        horizon_hours=1,
        target_timestamp=datetime(2026, 6, 1, 11),
        target_demand_mw=1010.0,
        current_demand_mw=1000.0,
        hour_of_day=10,
        day_of_week=0,
        source_quality_status="GOOD",
    )
    artifact = _valid_v2_artifact(row)
    artifact["feature_names"] = list(MODEL_VECTOR_FEATURE_NAMES[:-1])
    path = tmp_path / "bad-schema.joblib"
    joblib.dump(artifact, path)

    metadata = FrozenSnapshotModelService(path).metadata()

    assert metadata.status == "INVALID_ARTIFACT"
    assert any("feature order" in warning for warning in metadata.warnings)


def test_expected_artifact_hash_is_checked_before_deserialization(
    monkeypatch,
    tmp_path: Path,
):
    path = tmp_path / "untrusted.joblib"
    path.write_text("not even a joblib payload", encoding="utf-8")
    monkeypatch.setattr(
        "app.services.frozen_snapshot_model_service.settings."
        "FROZEN_DEMAND_MODEL_ARTIFACT_SHA256",
        "0" * 64,
    )

    metadata = FrozenSnapshotModelService(path).metadata()

    assert metadata.status == "ARTIFACT_HASH_MISMATCH"
    assert "not deserialized" in metadata.warnings[0]


def test_corrupt_unpinned_artifact_fails_closed(monkeypatch, tmp_path: Path):
    path = tmp_path / "corrupt.joblib"
    path.write_text("not a joblib payload", encoding="utf-8")
    monkeypatch.setattr(
        "app.services.frozen_snapshot_model_service.settings."
        "FROZEN_DEMAND_MODEL_ARTIFACT_SHA256",
        "",
    )

    metadata = FrozenSnapshotModelService(path).metadata()

    assert metadata.status == "INVALID_ARTIFACT"
    assert metadata.preprocessing_refit is False
    assert any("could not be loaded" in warning for warning in metadata.warnings)


def test_ready_unpinned_artifact_is_not_reported_as_validated(tmp_path: Path):
    row = ForecastTrainingRow(
        feature_timestamp=datetime(2026, 6, 1, 10),
        horizon_hours=1,
        target_timestamp=datetime(2026, 6, 1, 11),
        target_demand_mw=1010.0,
        current_demand_mw=1000.0,
        source_quality_status="GOOD",
    )
    path = tmp_path / "unpinned.joblib"
    joblib.dump(_valid_v2_artifact(row), path)

    metadata = FrozenSnapshotModelService(path).metadata()

    assert metadata.status == "READY"
    assert frozen_artifact_validation_status(metadata) == FROZEN_MODEL_UNPINNED_STATUS


def test_reviewed_hash_reports_technically_validated_prototype(
    monkeypatch,
    tmp_path: Path,
):
    row = ForecastTrainingRow(
        feature_timestamp=datetime(2026, 6, 1, 10),
        horizon_hours=1,
        target_timestamp=datetime(2026, 6, 1, 11),
        target_demand_mw=1010.0,
        current_demand_mw=1000.0,
        source_quality_status="GOOD",
    )
    path = tmp_path / "reviewed.joblib"
    joblib.dump(_valid_v2_artifact(row), path)
    expected_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    monkeypatch.setattr(
        settings,
        "FROZEN_DEMAND_MODEL_ARTIFACT_SHA256",
        expected_hash,
    )

    metadata = FrozenSnapshotModelService(path).metadata()

    assert metadata.status == "READY"
    assert frozen_artifact_validation_status(metadata) == FROZEN_MODEL_VALIDATION_STATUS


def test_v2_prediction_is_repeatable_without_mutating_artifact(tmp_path: Path):
    row = ForecastTrainingRow(
        feature_timestamp=datetime(2026, 6, 1, 10),
        horizon_hours=1,
        target_timestamp=datetime(2026, 6, 1, 11),
        target_demand_mw=1010.0,
        current_demand_mw=1000.0,
        hour_of_day=10,
        day_of_week=0,
        source_quality_status="GOOD",
    )
    path = tmp_path / "repeatable.joblib"
    joblib.dump(_valid_v2_artifact(row), path)
    service = FrozenSnapshotModelService(path)

    first = service.predict_rows({1: row})[1]
    second = service.predict_rows({1: row})[1]

    assert first == second


def test_v2_prediction_cannot_read_inference_target_demand(tmp_path: Path):
    row = ForecastTrainingRow(
        feature_timestamp=datetime(2026, 6, 1, 10),
        horizon_hours=1,
        target_timestamp=datetime(2026, 6, 1, 11),
        target_demand_mw=1010.0,
        current_demand_mw=1000.0,
        lag_1h_demand_mw=990.0,
        hour_of_day=10,
        day_of_week=0,
        source_quality_status="GOOD",
    )
    path = tmp_path / "target-blind.joblib"
    joblib.dump(_valid_v2_artifact(row), path)
    service = FrozenSnapshotModelService(path)

    original = service.predict_rows({1: row})[1][0]
    row.target_demand_mw = 9999.0
    altered = service.predict_rows({1: row})[1][0]

    assert original.forecast_demand_mw == altered.forecast_demand_mw
    assert original.forecast_timestamp == altered.forecast_timestamp
