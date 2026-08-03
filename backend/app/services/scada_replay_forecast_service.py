from __future__ import annotations

import json
from calendar import monthrange
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select

from app.core.config import settings
from app.database.session import SessionLocal
from app.models.demand_forecast import ScadaReplayForecastResult
from app.models.scada import ScadaGridSnapshot
from app.services.demand_forecast_model_service import MODEL_VERSION
from app.services.as_of_forecast_feature_service import AsOfForecastFeatureService
from app.services.frozen_snapshot_model_service import (
    FrozenSnapshotModelService,
    frozen_artifact_validation_status,
)


TRINIDAD_TZ = ZoneInfo("America/Port_of_Spain")


@dataclass(frozen=True)
class ScadaReplayForecastRefreshResult:
    source_cursor_at: datetime | None
    rows_stored: int
    source_snapshots: int
    training_rows: int
    status: str = "READY"
    warnings: tuple[str, ...] = ()


class ScadaReplayForecastService:
    """Persist expensive, cutoff-safe replay predictions outside API requests."""

    def __init__(
        self,
        session_factory=SessionLocal,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.session_factory = session_factory
        self.clock = clock or (lambda: datetime.now(TRINIDAD_TZ))

    def refresh_for_current_clock(self) -> ScadaReplayForecastRefreshResult:
        source_cursor = self.mapped_source_cursor()
        if source_cursor is None:
            return ScadaReplayForecastRefreshResult(
                None,
                0,
                0,
                0,
                status="UNAVAILABLE",
                warnings=("No complete SCADA source cursor is available",),
            )
        return self.refresh(source_cursor)

    def refresh(
        self,
        source_cursor_at: datetime,
        *,
        source_provider: str = "SCADA_ARCHIVE",
        data_mode: str = "HISTORICAL_REPLAY",
    ) -> ScadaReplayForecastRefreshResult:
        artifact_path = (
            settings.FROZEN_DEMAND_MODEL_ARTIFACT_PATH.strip()
            or settings.LIVE_SCADA_MODEL_ARTIFACT_PATH.strip()
        )
        frozen_service = FrozenSnapshotModelService(artifact_path or None)
        metadata = frozen_service.metadata()
        if metadata.status != "READY":
            return ScadaReplayForecastRefreshResult(
                source_cursor_at=source_cursor_at,
                rows_stored=0,
                source_snapshots=0,
                training_rows=0,
                status="UNAVAILABLE",
                warnings=(
                    f"Frozen model unavailable: {metadata.status}",
                    *metadata.warnings,
                ),
            )
        features = AsOfForecastFeatureService(
            session_factory=self.session_factory
        ).build(
            source_cursor_at,
            source_provider=source_provider,
            data_mode=data_mode,
            include_training_rows=False,
        )
        if features.diagnostics.status not in {"READY", "READY_WITH_WARNINGS"}:
            return ScadaReplayForecastRefreshResult(
                source_cursor_at=source_cursor_at,
                rows_stored=0,
                source_snapshots=features.diagnostics.source_snapshot_count,
                training_rows=0,
                status="UNAVAILABLE",
                warnings=features.diagnostics.warnings,
            )
        frozen_metadata, frozen_forecasts = frozen_service.predict_rows(
            features.inference_rows
        )
        issued_horizons = {item.horizon_hours for item in frozen_forecasts}
        if frozen_metadata.status != "READY" or issued_horizons != set(range(1, 7)):
            return ScadaReplayForecastRefreshResult(
                source_cursor_at=source_cursor_at,
                rows_stored=0,
                source_snapshots=features.diagnostics.source_snapshot_count,
                training_rows=0,
                status="UNAVAILABLE",
                warnings=(
                    "Frozen inference did not produce the complete +1h through +6h issue",
                    *frozen_metadata.warnings,
                ),
            )
        return self._store_frozen(
            source_cursor_at,
            features,
            frozen_metadata,
            frozen_forecasts,
        )

    def _store_frozen(self, source_cursor_at, features, metadata, forecasts):
        generated_at = datetime.now(timezone.utc)
        with self.session_factory() as session:
            session.execute(delete(ScadaReplayForecastResult))
            for forecast in forecasts:
                row = features.inference_rows[forecast.horizon_hours]
                session.add(
                    ScadaReplayForecastResult(
                        source_cursor_at=source_cursor_at,
                        feature_timestamp=row.feature_timestamp,
                        forecast_timestamp=forecast.forecast_timestamp,
                        horizon_hours=forecast.horizon_hours,
                        forecast_demand_mw=forecast.forecast_demand_mw,
                        forecast_uncertainty_mw=forecast.uncertainty_mw,
                        model_name=metadata.model_name or "Frozen model",
                        model_version=metadata.model_version or MODEL_VERSION,
                        baseline_name="release-gated",
                        baseline_forecast_mw=forecast.forecast_demand_mw,
                        quality_status="FROZEN_MODEL_INFERENCE",
                        mae=forecast.validation_mae_mw or forecast.uncertainty_mw,
                        rmse=forecast.validation_rmse_mw or forecast.uncertainty_mw,
                        mape=forecast.validation_mape_percent or 0.0,
                        residual_std=(
                            forecast.validation_residual_std_mw
                            or forecast.uncertainty_mw
                        ),
                        baseline_mae=_selected_baseline_mae(
                            forecast.selection_evidence,
                            forecast.validation_mae_mw or forecast.uncertainty_mw,
                        ),
                        ml_beats_baseline=True,
                        feature_profile=metadata.feature_profile or "unknown",
                        validation_status=frozen_artifact_validation_status(metadata),
                        training_span_hours=0,
                        train_row_count=(
                            metadata.training_row_count
                            or features.diagnostics.training_row_count
                        ),
                        test_row_count=0,
                        candidate_metrics=json.dumps(
                            {
                                "artifact_hash": metadata.artifact_hash,
                                "feature_fingerprint": (
                                    features.diagnostics.feature_fingerprint
                                ),
                                "data_mode": features.diagnostics.data_mode,
                                "source_provider": (
                                    features.diagnostics.source_provider
                                ),
                                "source_available_at": (
                                    features.diagnostics.latest_feature_available_at.isoformat()
                                    if features.diagnostics.latest_feature_available_at
                                    else None
                                ),
                                "weather_source": row.forecast_weather_source,
                                "weather_issued_at": (
                                    row.forecast_weather_issued_at.isoformat()
                                    if row.forecast_weather_issued_at
                                    else None
                                ),
                                "source_quality_status": row.source_quality_status,
                                "selection_evidence": forecast.selection_evidence,
                            },
                            sort_keys=True,
                        ),
                        confidence_lower_mw=forecast.lower_bound_mw,
                        confidence_upper_mw=forecast.upper_bound_mw,
                        confidence_level=0.90,
                        p10_demand_mw=forecast.lower_bound_mw,
                        p50_demand_mw=forecast.forecast_demand_mw,
                        p90_demand_mw=forecast.upper_bound_mw,
                        training_start_at=metadata.training_start_at,
                        training_end_at=metadata.training_end_at,
                        feature_importance="{}",
                        fallback_reason=None,
                        temperature_load_correlation=None,
                        similar_period_forecast_mw=None,
                        similar_examples="[]",
                        contributing_factors=json.dumps(forecast.reasons),
                        training_rows=(
                            metadata.training_row_count
                            or features.diagnostics.training_row_count
                        ),
                        generated_at=generated_at,
                    )
                )
            session.commit()
        return ScadaReplayForecastRefreshResult(
            source_cursor_at=source_cursor_at,
            rows_stored=len(forecasts),
            source_snapshots=features.diagnostics.source_snapshot_count,
            training_rows=features.diagnostics.training_row_count,
            status="READY",
            warnings=features.diagnostics.warnings,
        )

    def mapped_source_cursor(self) -> datetime | None:
        with self.session_factory() as session:
            snapshots = list(
                session.scalars(
                    select(ScadaGridSnapshot).order_by(ScadaGridSnapshot.timestamp)
                )
            )
        available = [
            _available_at(snapshot)
            for snapshot in snapshots
            if _available_at(snapshot).month == settings.DEMO_REPLAY_MONTH
        ]
        if not available:
            return None
        source_year = max(value.year for value in available)
        available = [value for value in available if value.year == source_year]
        now = self.clock()
        if now.tzinfo is not None:
            now = now.astimezone(TRINIDAD_TZ).replace(tzinfo=None)
        last_day = monthrange(source_year, settings.DEMO_REPLAY_MONTH)[1]
        requested = datetime(
            source_year,
            settings.DEMO_REPLAY_MONTH,
            min(max(1, now.day), last_day),
            now.hour,
        )
        return min(max(requested, min(available)), max(available))

    def forecasts_for_source_cursor(
        self,
        source_cursor_at: datetime,
    ) -> list[ScadaReplayForecastResult]:
        with self.session_factory() as session:
            return list(
                session.scalars(
                    select(ScadaReplayForecastResult)
                    .where(
                        ScadaReplayForecastResult.source_cursor_at
                        == _local_naive(source_cursor_at)
                    )
                    .order_by(ScadaReplayForecastResult.horizon_hours)
                )
            )


def _available_at(snapshot: ScadaGridSnapshot) -> datetime:
    return (snapshot.available_at or snapshot.timestamp).replace(
        minute=0,
        second=0,
        microsecond=0,
        tzinfo=None,
    )


def _selected_baseline_mae(
    evidence: dict[str, object],
    fallback: float,
) -> float:
    active = next(
        (
            float(item["mae"])
            for name, item in evidence.items()
            if name.startswith("baseline_")
            and isinstance(item, dict)
            and item.get("active_baseline") is True
            and isinstance(item.get("mae"), (int, float))
        ),
        None,
    )
    if active is not None:
        return active
    values = [
        float(item["mae"])
        for key, item in evidence.items()
        if key.startswith("baseline_")
        and isinstance(item, dict)
        and isinstance(item.get("mae"), (int, float))
    ]
    return min(values) if values else fallback
