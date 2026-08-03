from __future__ import annotations

import hashlib
from collections.abc import Hashable
from functools import lru_cache
from datetime import datetime
import math
from pathlib import Path
from typing import Any

import joblib

from app.core.config import settings
from app.schemas.live_scada_experiment import (
    ExperimentalForecastPoint,
    FrozenModelMetadata,
)
from app.services.demand_forecast_model_service import (
    FEATURE_COLUMNS,
    FEATURE_PROFILE,
    MODEL_VECTOR_FEATURE_NAMES,
    MODEL_VERSION,
)
from app.models.demand_forecast import ForecastTrainingRow
from app.services.demand_forecast_model_service import (
    _feature_vector,
    _load_state_anchor,
)
from app.services.frozen_model_artifact_service import (
    ARTIFACT_SCHEMA as ARTIFACT_SCHEMA_V3,
    ARTIFACT_SCHEMA_V2,
)
from app.services.demand_forecast_baselines import seasonal_naive_weekly_forecast
from app.services.demand_forecast_model_service import _empirical_prediction_interval
from app.services.similar_period_service import similar_period_forecast
from app.services.trinidad_time import local_naive


ARTIFACT_SCHEMA_V1 = "wgdss-frozen-demand-model-v1"
LATEST_ALLOWED_TRAINING_DATE = datetime.fromisoformat("2026-05-31T23:59:59")
FROZEN_MODEL_VALIDATION_STATUS = "TECHNICALLY_VALIDATED_PROTOTYPE"
FROZEN_MODEL_UNPINNED_STATUS = "UNPINNED_PROTOTYPE"


def frozen_artifact_validation_status(
    metadata: FrozenModelMetadata,
) -> str:
    """Return an integrity status without implying operational approval."""

    if metadata.status != "READY":
        return metadata.status
    expected_hash = settings.FROZEN_DEMAND_MODEL_ARTIFACT_SHA256.strip().lower()
    if not expected_hash:
        return FROZEN_MODEL_UNPINNED_STATUS
    if not metadata.artifact_hash or metadata.artifact_hash.lower() != expected_hash:
        return "ARTIFACT_HASH_MISMATCH"
    return FROZEN_MODEL_VALIDATION_STATUS


class FrozenSnapshotModelService:
    """Inference-only adapter for a previously fitted, serialized pipeline."""

    def __init__(self, artifact_path: str | Path | None) -> None:
        self.artifact_path = Path(artifact_path) if artifact_path else None

    def metadata(self) -> FrozenModelMetadata:
        if self.artifact_path is None or not self.artifact_path.is_file():
            return FrozenModelMetadata(
                status="NO_FROZEN_MODEL_ARTIFACT",
                model_name="Existing WGDSS demand ensemble (metadata only)",
                model_version=MODEL_VERSION,
                feature_profile=FEATURE_PROFILE,
                training_start_at=datetime.fromisoformat(
                    settings.MODEL_TRAINING_START_DATE
                ),
                training_end_at=datetime.fromisoformat(
                    settings.MODEL_TRAINING_END_DATE
                ),
                warnings=[
                    "The repository contains model metadata but no serialized "
                    "fitted estimator. Snapshot inference is unavailable; no "
                    "training or preprocessing refit was performed."
                ],
            )
        resolved_path = str(self.artifact_path.resolve())
        stat = self.artifact_path.stat()
        artifact_hash = _sha256_cached(
            resolved_path,
            stat.st_size,
            stat.st_mtime_ns,
        )
        expected_hash = settings.FROZEN_DEMAND_MODEL_ARTIFACT_SHA256.strip().lower()
        if expected_hash and artifact_hash.lower() != expected_hash:
            return FrozenModelMetadata(
                status="ARTIFACT_HASH_MISMATCH",
                model_name="Untrusted frozen demand artifact",
                model_version=None,
                feature_profile=None,
                artifact_hash=artifact_hash,
                artifact_path=self.artifact_path.name,
                snapshot_used_for_training=False,
                preprocessing_refit=False,
                warnings=[
                    "Frozen artifact SHA-256 does not match the configured release pin; "
                    "the file was not deserialized."
                ],
            )

        try:
            artifact = self._load()
        except Exception as exc:
            return FrozenModelMetadata(
                status="INVALID_ARTIFACT",
                model_name="Unreadable frozen demand artifact",
                model_version=None,
                feature_profile=None,
                artifact_hash=artifact_hash,
                artifact_path=self.artifact_path.name,
                snapshot_used_for_training=False,
                preprocessing_refit=False,
                warnings=[
                    "Frozen artifact could not be loaded as a valid release: "
                    f"{type(exc).__name__}"
                ],
            )
        training_end = _parse_datetime(artifact.get("training_end_at"))
        warnings: list[str] = []
        status = "READY"
        if artifact.get("schema_version") not in {ARTIFACT_SCHEMA_V1, ARTIFACT_SCHEMA_V2, ARTIFACT_SCHEMA_V3}:
            status = "INVALID_ARTIFACT"
            warnings.append("Unsupported frozen-model artifact schema")
        if training_end is None or _naive(training_end) > LATEST_ALLOWED_TRAINING_DATE:
            status = "LEAKAGE_GUARD_FAILED"
            warnings.append("Training must end by May 31, 2026")
        if bool(artifact.get("snapshot_used_for_training")):
            status = "LEAKAGE_GUARD_FAILED"
            warnings.append("Artifact metadata says the snapshot entered training")
        if artifact.get("schema_version") in {ARTIFACT_SCHEMA_V2, ARTIFACT_SCHEMA_V3}:
            manifest_warnings = _validate_manifest(artifact)
            if manifest_warnings and status == "READY":
                status = "INVALID_ARTIFACT"
            warnings.extend(manifest_warnings)
        return FrozenModelMetadata(
            status=status,
            model_name=artifact.get("model_name"),
            model_version=artifact.get("model_version"),
            feature_profile=artifact.get("feature_profile"),
            artifact_hash=artifact_hash,
            artifact_path=self.artifact_path.name,
            training_start_at=_parse_datetime(artifact.get("training_start_at")),
            training_end_at=training_end,
            training_row_count=(
                int(artifact["training_row_count"])
                if artifact.get("training_row_count") is not None
                else None
            ),
            snapshot_used_for_training=bool(
                artifact.get("snapshot_used_for_training", False)
            ),
            preprocessing_refit=False,
            warnings=warnings,
        )

    def predict_rows(
        self,
        inference_rows: dict[int, ForecastTrainingRow],
    ) -> tuple[FrozenModelMetadata, list[ExperimentalForecastPoint]]:
        """Run canonical-row inference without fitting or mutating preprocessing."""

        metadata, forecasts_by_horizon = self.predict_row_batches(inference_rows)
        return metadata, [
            forecasts_by_horizon[horizon]
            for horizon in sorted(forecasts_by_horizon)
        ]

    def predict_row_batches(
        self,
        inference_rows: dict[Hashable, ForecastTrainingRow],
    ) -> tuple[
        FrozenModelMetadata,
        dict[Hashable, ExperimentalForecastPoint],
    ]:
        """Vectorize frozen inference across independent as-of feature rows."""

        metadata = self.metadata()
        if metadata.status != "READY":
            return metadata, {}
        artifact = self._load()
        if artifact.get("schema_version") not in {ARTIFACT_SCHEMA_V2, ARTIFACT_SCHEMA_V3}:
            metadata.warnings.append("Canonical row inference requires v2 or v3 artifact")
            return metadata, {}
        horizon_models = artifact.get("horizon_models") or {}
        grouped: dict[
            int,
            list[tuple[Hashable, ForecastTrainingRow]],
        ] = {}
        for key, row in inference_rows.items():
            grouped.setdefault(int(row.horizon_hours), []).append((key, row))

        forecasts: dict[Hashable, ExperimentalForecastPoint] = {}
        for horizon, keyed_rows in sorted(grouped.items()):
            entry = horizon_models.get(horizon) or horizon_models.get(str(horizon))
            if not isinstance(entry, dict):
                metadata.warnings.append(f"No fitted model for +{horizon}h")
                continue
            if entry.get("entry_type") == "baseline":
                self._predict_baseline_rows(
                    metadata,
                    horizon,
                    entry,
                    keyed_rows,
                    forecasts,
                )
                continue
            estimator = entry.get("estimator")
            transform = entry.get("transform")
            candidate = entry.get("candidate")
            training_rows = entry.get("training_rows") or []
            if estimator is None or transform is None or candidate is None:
                metadata.warnings.append(f"Incomplete fitted state for +{horizon}h")
                continue
            vectors = [
                _feature_vector(row, transform)
                for _, row in keyed_rows
            ]
            scaler = entry.get("scaler")
            if scaler is not None:
                vectors = scaler.transform(vectors)
            raw_predictions = estimator.predict(vectors)
            sigma = max(0.0, float(entry.get("residual_std_mw", 0.0)))
            holdout_metrics = entry.get("holdout_metrics")
            holdout_metrics = (
                holdout_metrics if isinstance(holdout_metrics, dict) else {}
            )
            selection_evidence = entry.get("selection_evidence")
            selection_evidence = (
                selection_evidence if isinstance(selection_evidence, dict) else {}
            )
            for (key, row), raw_prediction in zip(
                keyed_rows,
                raw_predictions,
                strict=True,
            ):
                prediction = float(raw_prediction)
                if candidate.target_mode == "load_state_residual":
                    prediction += _load_state_anchor(row)
                if candidate.similarity_weight > 0:
                    similarity = similar_period_forecast(
                        training_rows,
                        row,
                        extra_holiday_dates=settings.FORECAST_EXTRA_HOLIDAY_DATES,
                    ).forecast_mw
                    if similarity is not None:
                        prediction = (
                            (1.0 - candidate.similarity_weight) * prediction
                            + candidate.similarity_weight * similarity
                        )
                prediction = max(
                    0.0,
                    prediction + float(entry.get("validation_bias_mw", 0.0)),
                )
                forecasts[key] = ExperimentalForecastPoint(
                    horizon_hours=horizon,
                    forecast_timestamp=row.target_timestamp,
                    forecast_demand_mw=round(prediction, 2),
                    uncertainty_mw=round(sigma, 2),
                    lower_bound_mw=round(max(0.0, prediction - 1.645 * sigma), 2),
                    upper_bound_mw=round(prediction + 1.645 * sigma, 2),
                    model_name=metadata.model_name or "Frozen model",
                    model_version=metadata.model_version or "unknown",
                    status="MODEL_INFERENCE",
                    input_quality=row.source_quality_status,
                    validation_mae_mw=_optional_float(holdout_metrics.get("mae")),
                    validation_rmse_mw=_optional_float(holdout_metrics.get("rmse")),
                    validation_mape_percent=_optional_float(
                        holdout_metrics.get("mape")
                    ),
                    validation_residual_std_mw=_optional_float(
                        holdout_metrics.get("residual_std")
                    ),
                    selection_evidence=selection_evidence,
                    reasons=[
                        "Frozen October-May estimator and preprocessing",
                        "No fit or preprocessing mutation during inference",
                    ],
                )
        return metadata, forecasts

    def _predict_baseline_rows(
        self,
        metadata: FrozenModelMetadata,
        horizon: int,
        entry: dict[str, Any],
        keyed_rows: list[tuple[Hashable, ForecastTrainingRow]],
        forecasts: dict[Hashable, ExperimentalForecastPoint],
    ) -> None:
        baseline_name = entry.get("baseline_name")
        if baseline_name != "seasonal_naive_weekly":
            metadata.warnings.append(
                f"Baseline +{horizon}h method {baseline_name!r} cannot be reproduced "
                "from a single row"
            )
            return
        sigma = max(0.0, float(entry.get("residual_std_mw", 0.0)))
        holdout_metrics = entry.get("holdout_metrics")
        holdout_metrics = holdout_metrics if isinstance(holdout_metrics, dict) else {}
        selection_evidence = entry.get("selection_evidence")
        selection_evidence = (
            selection_evidence if isinstance(selection_evidence, dict) else {}
        )
        residuals = tuple(float(value) for value in entry.get("calibration_residuals") or [])
        bias = float(entry.get("validation_bias_mw", 0.0))
        for key, row in keyed_rows:
            raw_prediction = seasonal_naive_weekly_forecast(row)
            if raw_prediction is None:
                metadata.warnings.append(
                    f"Baseline +{horizon}h seasonal_naive_weekly requires a weekly lag"
                )
                continue
            prediction = max(0.0, float(raw_prediction) + bias)
            lower, upper = _empirical_prediction_interval(
                prediction,
                residuals,
                minimum_half_width=1.645 * sigma,
            )
            forecasts[key] = ExperimentalForecastPoint(
                horizon_hours=horizon,
                forecast_timestamp=row.target_timestamp,
                forecast_demand_mw=round(prediction, 2),
                uncertainty_mw=round(sigma, 2),
                lower_bound_mw=round(lower, 2),
                upper_bound_mw=round(upper, 2),
                model_name=baseline_name,
                model_version=metadata.model_version or "unknown",
                status="MODEL_INFERENCE",
                input_quality=row.source_quality_status,
                validation_mae_mw=_optional_float(holdout_metrics.get("mae")),
                validation_rmse_mw=_optional_float(holdout_metrics.get("rmse")),
                validation_mape_percent=_optional_float(holdout_metrics.get("mape")),
                validation_residual_std_mw=_optional_float(
                    holdout_metrics.get("residual_std")
                ),
                selection_evidence=selection_evidence,
                reasons=[
                    "Frozen baseline-active seasonal_naive_weekly method",
                    "No fit or preprocessing mutation during inference",
                ],
            )

    def _load(self) -> dict[str, Any]:
        if self.artifact_path is None:
            raise FileNotFoundError("Frozen model artifact path is not configured")
        return _load_artifact(
            str(self.artifact_path.resolve()),
            self.artifact_path.stat().st_size,
            self.artifact_path.stat().st_mtime_ns,
        )


def _parse_datetime(value: object) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


def _naive(value: datetime) -> datetime:
    # Convert rather than strip; see app/services/trinidad_time.py.
    return local_naive(value)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@lru_cache(maxsize=8)
def _sha256_cached(path: str, _size: int, _mtime_ns: int) -> str:
    return _sha256(Path(path))


@lru_cache(maxsize=4)
def _load_artifact(path: str, _size: int, _mtime_ns: int) -> dict[str, Any]:
    artifact = joblib.load(path)
    if not isinstance(artifact, dict):
        raise ValueError("Frozen model artifact must be a dictionary")
    return artifact


def _validate_manifest(artifact: dict[str, Any]) -> list[str]:
    warnings: list[str] = []
    if artifact.get("model_version") != MODEL_VERSION:
        warnings.append("Artifact model version does not match the running inference code")
    if artifact.get("feature_profile") != FEATURE_PROFILE:
        warnings.append("Artifact feature profile does not match the running inference code")
    if tuple(artifact.get("feature_columns") or ()) != FEATURE_COLUMNS:
        warnings.append("Artifact base feature order does not match the running code")
    if tuple(artifact.get("feature_names") or ()) != MODEL_VECTOR_FEATURE_NAMES:
        warnings.append("Artifact model-vector feature order does not match the running code")
    if artifact.get("feature_vector_length") != len(MODEL_VECTOR_FEATURE_NAMES):
        warnings.append("Artifact model-vector length is invalid")
    if not isinstance(artifact.get("training_row_count"), int) or int(
        artifact.get("training_row_count") or 0
    ) <= 0:
        warnings.append("Artifact training-row count is missing or invalid")
    if not isinstance(artifact.get("training_source_hashes"), list):
        warnings.append("Artifact training source hashes are missing")
    if not isinstance(artifact.get("training_source_labels"), list):
        warnings.append("Artifact training source labels are missing")
    calendar_configuration = artifact.get("calendar_configuration")
    expected_calendar = {
        "extra_holiday_dates": settings.FORECAST_EXTRA_HOLIDAY_DATES,
    }
    if calendar_configuration != expected_calendar:
        warnings.append("Artifact calendar configuration differs from runtime settings")

    horizon_models = artifact.get("horizon_models")
    if not isinstance(horizon_models, dict):
        warnings.append("Artifact horizon model manifest is missing")
        return warnings
    normalized_horizons: set[int] = set()
    for key in horizon_models:
        try:
            normalized_horizons.add(int(key))
        except (TypeError, ValueError):
            warnings.append(f"Artifact contains an invalid horizon key: {key!r}")
    if normalized_horizons != set(range(1, 7)):
        warnings.append("Artifact must contain exactly the direct +1h through +6h models")

    for horizon in sorted(normalized_horizons & set(range(1, 7))):
        entry = horizon_models.get(horizon) or horizon_models.get(str(horizon))
        if not isinstance(entry, dict):
            warnings.append(f"Artifact +{horizon}h fitted state is missing")
            continue
        if entry.get("entry_type") == "baseline":
            _validate_baseline_entry(warnings, horizon, entry)
            continue
        estimator = entry.get("estimator")
        transform = entry.get("transform")
        candidate = entry.get("candidate")
        if estimator is None or not callable(getattr(estimator, "predict", None)):
            warnings.append(f"Artifact +{horizon}h estimator is not prediction-capable")
        if transform is None:
            warnings.append(f"Artifact +{horizon}h preprocessing transform is missing")
        else:
            fill_values = getattr(transform, "fill_values", {})
            if tuple(fill_values) != FEATURE_COLUMNS:
                warnings.append(f"Artifact +{horizon}h fill-value feature order is invalid")
            if not set(getattr(transform, "lower_bounds", {})).issubset(FEATURE_COLUMNS):
                warnings.append(f"Artifact +{horizon}h lower clipping bounds are invalid")
            if not set(getattr(transform, "upper_bounds", {})).issubset(FEATURE_COLUMNS):
                warnings.append(f"Artifact +{horizon}h upper clipping bounds are invalid")
            if getattr(transform, "temperature_profile", None) is None:
                warnings.append(f"Artifact +{horizon}h temperature profile is missing")
        if candidate is None or not getattr(candidate, "candidate_id", None):
            warnings.append(f"Artifact +{horizon}h selected candidate is missing")
        try:
            sigma = float(entry.get("residual_std_mw"))
        except (TypeError, ValueError):
            sigma = float("nan")
        if not math.isfinite(sigma) or sigma <= 0:
            warnings.append(f"Artifact +{horizon}h uncertainty calibration is invalid")
        if not isinstance(entry.get("selection_evidence"), dict):
            warnings.append(f"Artifact +{horizon}h selection evidence is missing")
        holdout_metrics = entry.get("holdout_metrics")
        if not isinstance(holdout_metrics, dict):
            warnings.append(f"Artifact +{horizon}h holdout evidence is missing")
        else:
            for metric_name in ("mae", "rmse", "mape", "residual_std"):
                try:
                    metric = float(holdout_metrics.get(metric_name))
                except (TypeError, ValueError):
                    metric = float("nan")
                if not math.isfinite(metric) or metric < 0:
                    warnings.append(
                        f"Artifact +{horizon}h holdout {metric_name} is invalid"
                    )
        if entry.get("ml_beats_baseline") is not True:
            warnings.append(
                f"Artifact +{horizon}h did not pass the chronological baseline gate"
            )
        if not isinstance(entry.get("selected_baseline_name"), str):
            warnings.append(
                f"Artifact +{horizon}h selected baseline name is missing"
            )
        try:
            baseline_mae = float(entry.get("selected_baseline_mae"))
            model_mae = float(
                holdout_metrics.get("mae")
                if isinstance(holdout_metrics, dict)
                else float("nan")
            )
        except (TypeError, ValueError):
            baseline_mae = model_mae = float("nan")
        if (
            not math.isfinite(baseline_mae)
            or baseline_mae <= 0
            or not math.isfinite(model_mae)
            or model_mae >= baseline_mae
        ):
            warnings.append(
                f"Artifact +{horizon}h baseline comparison evidence is invalid"
            )
    return warnings


def _validate_baseline_entry(
    warnings: list[str],
    horizon: int,
    entry: dict[str, Any],
) -> None:
    if entry.get("baseline_name") != "seasonal_naive_weekly":
        warnings.append(
            f"Artifact +{horizon}h baseline cannot be reproduced from a single row"
        )
    try:
        bias = float(entry.get("validation_bias_mw"))
    except (TypeError, ValueError):
        bias = float("nan")
    if not math.isfinite(bias):
        warnings.append(f"Artifact +{horizon}h baseline bias correction is invalid")
    residuals = entry.get("calibration_residuals")
    if not isinstance(residuals, list) or not residuals:
        warnings.append(f"Artifact +{horizon}h baseline calibration residuals are missing")
    else:
        try:
            residual_values = [float(value) for value in residuals]
        except (TypeError, ValueError):
            residual_values = []
        if not residual_values or any(
            not math.isfinite(value) for value in residual_values
        ):
            warnings.append(
                f"Artifact +{horizon}h baseline calibration residuals are invalid"
            )
    try:
        sigma = float(entry.get("residual_std_mw"))
    except (TypeError, ValueError):
        sigma = float("nan")
    if not math.isfinite(sigma) or sigma <= 0:
        warnings.append(f"Artifact +{horizon}h uncertainty calibration is invalid")
    holdout_metrics = entry.get("holdout_metrics")
    if not isinstance(holdout_metrics, dict):
        warnings.append(f"Artifact +{horizon}h holdout evidence is missing")
    else:
        for metric_name in ("mae", "rmse", "mape", "residual_std"):
            try:
                metric = float(holdout_metrics.get(metric_name))
            except (TypeError, ValueError):
                metric = float("nan")
            if not math.isfinite(metric) or metric < 0:
                warnings.append(
                    f"Artifact +{horizon}h holdout {metric_name} is invalid"
                )
    if entry.get("ml_beats_baseline") is not False:
        warnings.append(f"Artifact +{horizon}h baseline must not claim ML won")
    if not isinstance(entry.get("selected_baseline_name"), str):
        warnings.append(f"Artifact +{horizon}h selected baseline name is missing")


def _optional_float(value: object) -> float | None:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None
