from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError

from app.database.session import SessionLocal
from app.core.config import settings
from app.models.demand_forecast import DemandForecastResult, ScadaReplayForecastResult
from app.models.scada import ScadaArchiveImportRun, ScadaGridSnapshot
from app.schemas.model_status import (
    BaselineComparisonResponse,
    DemandForecastBundleResponse,
    DemandForecastHorizonResponse,
    ModelMetricsResponse,
    ModelStatusResponse,
    ScadaPeriodStatusResponse,
    ScadaStatusResponse,
)
from app.services.trinidad_time import local_naive
from app.services.risk_probability_engine import (
    OperatingForecastPoint,
    OperatingRiskInput,
    RiskProbabilityEngine,
    risk_result_details,
)


class ModelStatusService:
    def __init__(self, session_factory=SessionLocal) -> None:
        self.session_factory = session_factory

    def get_demand_forecast_bundle(self) -> DemandForecastBundleResponse | None:
        try:
            with self.session_factory() as session:
                rows = list(
                    session.scalars(
                        select(DemandForecastResult).order_by(
                            DemandForecastResult.horizon_hours,
                            DemandForecastResult.generated_at.desc(),
                        )
                    )
                )
        except SQLAlchemyError:
            return None

        if not rows:
            return None

        latest_by_horizon: dict[int, DemandForecastResult] = {}
        newest_generated_at = max(_as_utc(row.generated_at) for row in rows)
        for row in rows:
            if _as_utc(row.generated_at) != newest_generated_at:
                continue
            latest_by_horizon.setdefault(row.horizon_hours, row)

        if not latest_by_horizon:
            return None

        return DemandForecastBundleResponse(
            horizons=[
                DemandForecastHorizonResponse(
                    horizon_hours=row.horizon_hours,
                    forecast_timestamp=row.forecast_timestamp,
                    forecast_demand_mw=row.forecast_demand_mw,
                    forecast_uncertainty_mw=row.forecast_uncertainty_mw,
                    model_name=row.model_name,
                    model_version=row.model_version,
                    baseline_name=row.baseline_name,
                    baseline_forecast_mw=row.baseline_forecast_mw,
                    quality_status=row.quality_status,
                    feature_timestamp=(
                        row.forecast_timestamp
                        - _horizon_delta(row.horizon_hours)
                    ),
                    generated_at=row.generated_at,
                    feature_profile=row.feature_profile,
                    validation_status=row.validation_status,
                    training_rows=row.train_row_count + row.test_row_count,
                    confidence_lower_mw=row.confidence_lower_mw,
                    confidence_upper_mw=row.confidence_upper_mw,
                    confidence_level=row.confidence_level,
                    p10_demand_mw=(
                        row.p10_demand_mw
                        if row.p10_demand_mw > 0
                        else row.confidence_lower_mw
                    ),
                    p50_demand_mw=(
                        row.p50_demand_mw
                        if row.p50_demand_mw > 0
                        else row.forecast_demand_mw
                    ),
                    p90_demand_mw=(
                        row.p90_demand_mw
                        if row.p90_demand_mw > 0
                        else row.confidence_upper_mw
                    ),
                    training_start_at=row.training_start_at,
                    training_end_at=row.training_end_at,
                    feature_importance=_json_float_object(row.feature_importance),
                    fallback_reason=row.fallback_reason,
                    temperature_load_correlation=(
                        row.temperature_load_correlation
                    ),
                    similar_period_forecast_mw=row.similar_period_forecast_mw,
                    similar_examples=_json_list(row.similar_examples),
                    contributing_factors=_json_string_list(
                        row.contributing_factors
                    ),
                    mae=row.mae,
                    rmse=row.rmse,
                    mape=row.mape,
                    residual_std=row.residual_std,
                    peak_error_mw=_candidate_metric(
                        row.candidate_metrics,
                        "peak_error_mw",
                    ),
                )
                for row in latest_by_horizon.values()
            ]
        )

    def get_frozen_demand_forecast_bundle(
        self,
        data_mode: str,
    ) -> DemandForecastBundleResponse | None:
        rows = self._latest_frozen_cohort(data_mode)
        if not rows:
            return None
        return DemandForecastBundleResponse(
            horizons=[_frozen_horizon_response(row) for row in rows]
        )

    def get_frozen_model_status(self, data_mode: str) -> ModelStatusResponse | None:
        rows = self._latest_frozen_cohort(data_mode)
        if not rows:
            return None
        primary = rows[0]
        evidence = _json_object(primary.candidate_metrics)
        return ModelStatusResponse(
            active_model=primary.model_name,
            model_version=primary.model_version,
            mode=primary.quality_status,
            trained_through=primary.training_end_at,
            generated_at=primary.generated_at,
            feature_profile=primary.feature_profile,
            validation_status=primary.validation_status,
            training_span_hours=primary.training_span_hours,
            train_row_count=primary.train_row_count,
            test_row_count=primary.test_row_count,
            candidate_metrics=evidence,
            feature_importance=_json_float_object(primary.feature_importance),
            fallback_reason=primary.fallback_reason,
            training_start_at=primary.training_start_at,
            training_end_at=primary.training_end_at,
            metrics=ModelMetricsResponse(
                mae=primary.mae,
                rmse=primary.rmse,
                mape=primary.mape,
                residual_std=primary.residual_std,
                peak_error_mw=None,
            ),
            baseline_comparison=BaselineComparisonResponse(
                best_baseline=primary.baseline_name,
                ml_beats_baseline=primary.ml_beats_baseline,
            ),
        )

    def get_frozen_operating_risk_payload(
        self,
        data_mode: str,
    ) -> dict[str, object] | None:
        forecasts = self._latest_frozen_cohort(data_mode)
        if not forecasts:
            return None
        issue_time = forecasts[0].source_cursor_at
        try:
            with self.session_factory() as session:
                scada = session.scalar(
                    select(ScadaGridSnapshot)
                    .where(
                        ScadaGridSnapshot.timestamp <= issue_time,
                        or_(
                            ScadaGridSnapshot.available_at.is_(None),
                            ScadaGridSnapshot.available_at <= issue_time,
                        ),
                    )
                    .order_by(ScadaGridSnapshot.timestamp.desc())
                    .limit(1)
                )
        except SQLAlchemyError:
            return None
        if (
            scada is None
            or scada.current_demand_mw is None
            or scada.online_capacity_mw is None
            or scada.quality_status not in {"GOOD", "USABLE_WITH_WARNING"}
        ):
            return None

        one_hour = forecasts[0]
        profile = tuple(
            OperatingForecastPoint(
                horizon_minutes=row.horizon_hours * 60,
                forecast_demand_mw=row.forecast_demand_mw,
                forecast_uncertainty_mw=row.forecast_uncertainty_mw,
                confidence=0.9,
                forecast_timestamp=row.forecast_timestamp,
                confidence_lower_mw=row.confidence_lower_mw,
                confidence_upper_mw=row.confidence_upper_mw,
                confidence_level=row.confidence_level,
                uncertainty_source="FROZEN_HOLDOUT_RESIDUALS",
            )
            for row in forecasts
        )
        result = RiskProbabilityEngine().evaluate(
            OperatingRiskInput(
                forecast_demand_mw=one_hour.forecast_demand_mw,
                forecast_uncertainty_mw=one_hour.forecast_uncertainty_mw,
                current_demand_mw=scada.current_demand_mw,
                online_capacity_mw=scada.online_capacity_mw,
                available_capacity_mw=scada.available_capacity_mw,
                spinning_reserve_mw=scada.spinning_reserve_mw,
                historical_validation_mae_mw=one_hour.mae,
                historical_validation_rmse_mw=one_hour.rmse,
                forecast_profile=profile,
                available_capacity_is_verified=not bool(scada.missing_fields.strip()),
                data_quality_status=scada.quality_status,
                data_quality_warnings=tuple(
                    warning
                    for warning in (
                        scada.quality_notes,
                        *_json_string_list(scada.anomaly_flags),
                    )
                    if warning
                ),
            )
        )
        forecast_demand_30m = round(
            scada.current_demand_mw
            + (one_hour.forecast_demand_mw - scada.current_demand_mw) * 0.5,
            4,
        )
        return {
            "engine_version": result.engine_version,
            "policy_status": result.policy_status,
            "probability_score": result.probability_score,
            "risk_level": result.risk_level,
            "forecast_demand_30m": forecast_demand_30m,
            "forecast_demand_60m": one_hour.forecast_demand_mw,
            "recommendation": _dashboard_recommendation(result.recommendation),
            "factors": result.reasons,
            "reason": "; ".join(result.reasons),
            **risk_result_details(result),
        }

    def _latest_frozen_cohort(
        self,
        data_mode: str,
    ) -> list[ScadaReplayForecastResult]:
        expected_issue_time = (
            self._expected_batch_issue_time()
            if data_mode == "BATCH_SCADA_EXPORT"
            else None
        )
        if data_mode == "BATCH_SCADA_EXPORT" and expected_issue_time is None:
            return []
        try:
            with self.session_factory() as session:
                rows = list(
                    session.scalars(
                        select(ScadaReplayForecastResult).order_by(
                            ScadaReplayForecastResult.source_cursor_at.desc(),
                            ScadaReplayForecastResult.horizon_hours,
                        )
                    )
                )
        except SQLAlchemyError:
            return []
        cohorts: dict[datetime, list[ScadaReplayForecastResult]] = {}
        for row in rows:
            evidence = _json_object(row.candidate_metrics)
            if (
                row.quality_status != "FROZEN_MODEL_INFERENCE"
                or evidence.get("data_mode") != data_mode
                or (
                    expected_issue_time is not None
                    and row.source_cursor_at != expected_issue_time
                )
            ):
                continue
            cohorts.setdefault(row.source_cursor_at, []).append(row)
        for cohort in cohorts.values():
            ordered = sorted(cohort, key=lambda item: item.horizon_hours)
            if {row.horizon_hours for row in ordered} == set(range(1, 7)):
                return ordered
        return []

    def _expected_batch_issue_time(self) -> datetime | None:
        now = datetime.now(ZoneInfo("America/Port_of_Spain")).replace(
            tzinfo=None
        )
        try:
            with self.session_factory() as session:
                snapshot = session.scalar(
                    select(ScadaGridSnapshot)
                    .where(
                        ScadaGridSnapshot.quality_status.in_(
                            ("GOOD", "USABLE_WITH_WARNING")
                        ),
                        ScadaGridSnapshot.current_demand_mw.is_not(None),
                        ScadaGridSnapshot.temperature_c.is_not(None),
                        ScadaGridSnapshot.spinning_reserve_mw.is_not(None),
                        ScadaGridSnapshot.available_capacity_mw.is_not(None),
                        ScadaGridSnapshot.online_capacity_mw.is_not(None),
                        ScadaGridSnapshot.missing_fields == "",
                        ScadaGridSnapshot.timestamp <= now,
                        or_(
                            ScadaGridSnapshot.available_at.is_(None),
                            ScadaGridSnapshot.available_at <= now,
                        ),
                    )
                    .order_by(ScadaGridSnapshot.timestamp.desc())
                    .limit(1)
                )
        except SQLAlchemyError:
            return None
        if snapshot is None:
            return None
        available_at = snapshot.available_at or snapshot.timestamp
        available_at = local_naive(available_at)
        floored = available_at.replace(minute=0, second=0, microsecond=0)
        issue_time = (
            floored
            if available_at == floored
            else floored + timedelta(hours=1)
        )
        return issue_time if issue_time <= now else None

    def get_model_status(self) -> ModelStatusResponse | None:
        try:
            with self.session_factory() as session:
                latest = session.scalar(
                    select(DemandForecastResult).order_by(
                        DemandForecastResult.generated_at.desc(),
                        DemandForecastResult.horizon_hours,
                    )
                )
        except SQLAlchemyError:
            return None

        if latest is None:
            return None

        return ModelStatusResponse(
            active_model=latest.model_name,
            model_version=latest.model_version,
            mode=latest.quality_status,
            trained_through=latest.training_end_at,
            generated_at=latest.generated_at,
            feature_profile=latest.feature_profile,
            validation_status=latest.validation_status,
            training_span_hours=latest.training_span_hours,
            train_row_count=latest.train_row_count,
            test_row_count=latest.test_row_count,
            candidate_metrics=_json_object(latest.candidate_metrics),
            feature_importance=_json_float_object(latest.feature_importance),
            fallback_reason=latest.fallback_reason,
            training_start_at=latest.training_start_at,
            training_end_at=latest.training_end_at,
            metrics=ModelMetricsResponse(
                mae=latest.mae,
                rmse=latest.rmse,
                mape=latest.mape,
                residual_std=latest.residual_std,
                peak_error_mw=_candidate_metric(
                    latest.candidate_metrics,
                    "peak_error_mw",
                ),
            ),
            baseline_comparison=BaselineComparisonResponse(
                best_baseline=latest.baseline_name,
                ml_beats_baseline=latest.ml_beats_baseline,
            ),
        )

    def get_scada_status(
        self,
        *,
        mode: str = "historical_replay",
        as_of: datetime | None = None,
    ) -> ScadaStatusResponse | None:
        latest = self.get_latest_scada_snapshot(as_of=as_of)

        if latest is None:
            return None

        try:
            with self.session_factory() as session:
                archive = session.scalar(
                    select(ScadaArchiveImportRun).order_by(
                        ScadaArchiveImportRun.imported_at.desc()
                    )
                )
        except SQLAlchemyError:
            archive = None
        archive_report = _json_object(archive.validation_report) if archive else {}
        alignment_report = archive_report.get("alignment_validation")
        alignment_report = alignment_report if isinstance(alignment_report, dict) else {}
        alignment_metrics = alignment_report.get("method_metrics")
        period_reports = _scada_period_reports(archive_report)
        known_gaps = [
            f"{item.period}: missing {', '.join(item.missing_tags)}"
            for item in period_reports
            if item.missing_tags
        ]
        return ScadaStatusResponse(
            mode=mode,
            source=latest.source,
            source_provider=(
                "batch_scada_export"
                if mode == "batch_scada_export"
                else "csv_trend_export"
            ),
            latest_snapshot=latest.timestamp,
            available_at=latest.available_at or latest.timestamp,
            quality_status=latest.quality_status,
            missing_fields=latest.missing_fields,
            coverage_percent=latest.coverage_percent,
            quality_notes=latest.quality_notes,
            anomaly_flags=_json_string_list(latest.anomaly_flags),
            field_provenance=_json_object(latest.field_provenance),
            formula_version=latest.formula_version,
            archive_source=archive.source_filename if archive else None,
            archive_import_status=archive.import_status if archive else None,
            archive_validation_status=(
                str(archive_report.get("validation_status"))
                if archive_report.get("validation_status")
                else None
            ),
            archive_data_start_at=archive.data_start_at if archive else None,
            archive_data_end_at=archive.data_end_at if archive else None,
            period_reports=period_reports,
            known_data_gaps=known_gaps,
            alignment_validation_status=(
                str(alignment_report.get("validation_status"))
                if alignment_report.get("validation_status")
                else None
            ),
            alignment_selected_method=(
                str(alignment_report.get("selected_method"))
                if alignment_report.get("selected_method")
                else None
            ),
            alignment_mismatch_count=(
                int(alignment_report.get("mismatch_count", 0))
                if alignment_report
                else None
            ),
            alignment_method_metrics=(
                [item for item in alignment_metrics if isinstance(item, dict)]
                if isinstance(alignment_metrics, list)
                else []
            ),
        )

    def get_operating_risk_payload(
        self,
        reference_time: datetime | None = None,
    ) -> dict[str, object] | None:
        try:
            with self.session_factory() as session:
                forecasts = list(
                    session.scalars(
                        select(DemandForecastResult).order_by(
                            DemandForecastResult.generated_at.desc(),
                            DemandForecastResult.horizon_hours,
                        )
                    )
                )
                scada = session.scalar(
                    select(ScadaGridSnapshot).order_by(ScadaGridSnapshot.timestamp.desc())
                )
        except SQLAlchemyError:
            return None

        if not forecasts or scada is None:
            return None
        newest_generated_at = max(_as_utc(row.generated_at) for row in forecasts)
        forecast_cohort = [
            row
            for row in forecasts
            if _as_utc(row.generated_at) == newest_generated_at
            and self._is_live_forecast_pair(row, scada, reference_time)
        ]
        one_hour = next(
            (row for row in forecast_cohort if row.horizon_hours == 1),
            None,
        )
        if one_hour is None:
            return None

        profile = tuple(
            OperatingForecastPoint(
                horizon_minutes=row.horizon_hours * 60,
                forecast_demand_mw=row.forecast_demand_mw,
                forecast_uncertainty_mw=row.forecast_uncertainty_mw,
                confidence=(
                    0.9 if row.validation_status == "VALIDATED" else 0.75
                ),
                forecast_timestamp=row.forecast_timestamp,
                confidence_lower_mw=row.confidence_lower_mw,
                confidence_upper_mw=row.confidence_upper_mw,
                confidence_level=row.confidence_level or 0.90,
                uncertainty_source="CALIBRATED_HISTORICAL_RESIDUALS",
            )
            for row in sorted(forecast_cohort, key=lambda item: item.horizon_hours)
        )

        result = RiskProbabilityEngine().evaluate(
            OperatingRiskInput(
                forecast_demand_mw=one_hour.forecast_demand_mw,
                forecast_uncertainty_mw=one_hour.forecast_uncertainty_mw,
                current_demand_mw=scada.current_demand_mw,
                online_capacity_mw=scada.online_capacity_mw,
                available_capacity_mw=scada.available_capacity_mw,
                spinning_reserve_mw=scada.spinning_reserve_mw,
                historical_validation_mae_mw=one_hour.mae,
                historical_validation_rmse_mw=one_hour.rmse,
                forecast_profile=profile,
                available_capacity_is_verified=not bool(
                    scada.missing_fields.strip()
                ),
                data_quality_status=scada.quality_status,
                data_quality_warnings=tuple(
                    warning
                    for warning in (
                        scada.quality_notes,
                        *_json_string_list(scada.anomaly_flags),
                    )
                    if warning
                ),
            )
        )
        forecast_demand_30m = (
            round(
                scada.current_demand_mw
                + (one_hour.forecast_demand_mw - scada.current_demand_mw) * 0.5,
                4,
            )
            if scada.current_demand_mw is not None
            else one_hour.forecast_demand_mw
        )
        forecast_demand_60m = one_hour.forecast_demand_mw
        return {
            "engine_version": result.engine_version,
            "policy_status": result.policy_status,
            "probability_score": result.probability_score,
            "risk_level": result.risk_level,
            "forecast_demand_30m": forecast_demand_30m,
            "forecast_demand_60m": forecast_demand_60m,
            "recommendation": _dashboard_recommendation(result.recommendation),
            "factors": result.reasons,
            "reason": "; ".join(result.reasons),
            **risk_result_details(result),
        }

    @staticmethod
    def _is_live_forecast_pair(
        forecast: DemandForecastResult,
        scada: ScadaGridSnapshot,
        reference_time: datetime | None,
    ) -> bool:
        now = _as_utc(reference_time or datetime.now(timezone.utc))
        generated_at = _as_utc(forecast.generated_at)
        forecast_timestamp = _as_utc(forecast.forecast_timestamp)
        scada_timestamp = _as_utc(scada.available_at or scada.timestamp)
        max_age = settings.MODEL_FORECAST_STALE_AFTER_SECONDS

        if forecast.quality_status not in {"BASELINE_ACTIVE", "ML_ACTIVE"}:
            return False
        if scada.quality_status != "GOOD" or bool(scada.missing_fields.strip()):
            return False
        if generated_at > now or (now - generated_at).total_seconds() > max_age:
            return False
        if scada_timestamp > now or (now - scada_timestamp).total_seconds() > max_age:
            return False
        if forecast_timestamp <= scada_timestamp:
            return False
        expected_seconds = forecast.horizon_hours * 3600
        actual_seconds = (forecast_timestamp - scada_timestamp).total_seconds()
        return 0 < actual_seconds <= expected_seconds + 900

    def get_latest_scada_snapshot(
        self,
        *,
        as_of: datetime | None = None,
    ) -> ScadaGridSnapshot | None:
        try:
            with self.session_factory() as session:
                query = select(ScadaGridSnapshot)
                if as_of is not None:
                    query = query.where(
                        ScadaGridSnapshot.timestamp <= local_naive(as_of),
                        or_(
                            ScadaGridSnapshot.available_at.is_(None),
                            ScadaGridSnapshot.available_at
                            <= local_naive(as_of),
                        ),
                    )
                return session.scalar(
                    query.order_by(ScadaGridSnapshot.timestamp.desc()).limit(1)
                )
        except SQLAlchemyError:
            return None


def _dashboard_recommendation(recommendation: str) -> str:
    if recommendation == "PREPARE ADDITIONAL GENERATION / START ADDITIONAL TURBINE":
        return "START ADDITIONAL TURBINE"
    return recommendation


def _frozen_horizon_response(
    row: ScadaReplayForecastResult,
) -> DemandForecastHorizonResponse:
    return DemandForecastHorizonResponse(
        horizon_hours=row.horizon_hours,
        forecast_timestamp=row.forecast_timestamp,
        forecast_demand_mw=row.forecast_demand_mw,
        forecast_uncertainty_mw=row.forecast_uncertainty_mw,
        model_name=row.model_name,
        model_version=row.model_version,
        baseline_name=row.baseline_name,
        baseline_forecast_mw=row.baseline_forecast_mw,
        quality_status=row.quality_status,
        feature_timestamp=row.feature_timestamp,
        generated_at=row.generated_at,
        feature_profile=row.feature_profile,
        validation_status=row.validation_status,
        training_rows=row.train_row_count + row.test_row_count,
        confidence_lower_mw=row.confidence_lower_mw,
        confidence_upper_mw=row.confidence_upper_mw,
        confidence_level=row.confidence_level,
        p10_demand_mw=row.p10_demand_mw,
        p50_demand_mw=row.p50_demand_mw,
        p90_demand_mw=row.p90_demand_mw,
        training_start_at=row.training_start_at,
        training_end_at=row.training_end_at,
        feature_importance=_json_float_object(row.feature_importance),
        fallback_reason=row.fallback_reason,
        temperature_load_correlation=row.temperature_load_correlation,
        similar_period_forecast_mw=row.similar_period_forecast_mw,
        similar_examples=_json_list(row.similar_examples),
        contributing_factors=_json_string_list(row.contributing_factors),
        mae=row.mae,
        rmse=row.rmse,
        mape=row.mape,
        residual_std=row.residual_std,
        peak_error_mw=None,
    )


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _horizon_delta(horizon_hours: int) -> timedelta:
    return timedelta(hours=horizon_hours)


def _json_object(value: str) -> dict[str, object]:
    try:
        parsed = json.loads(value or "{}")
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _json_float_object(value: str) -> dict[str, float]:
    return {
        str(key): float(item)
        for key, item in _json_object(value).items()
        if isinstance(item, (int, float))
    }


def _candidate_metric(value: str, name: str) -> float | None:
    active = _json_object(value).get("active")
    if not isinstance(active, dict):
        return None
    metric = active.get(name)
    return float(metric) if isinstance(metric, (int, float)) else None


def _json_list(value: str) -> list[dict[str, object]]:
    try:
        parsed = json.loads(value or "[]")
    except (TypeError, ValueError):
        return []
    return [item for item in parsed if isinstance(item, dict)] if isinstance(parsed, list) else []


def _json_string_list(value: str) -> list[str]:
    try:
        parsed = json.loads(value or "[]")
    except (TypeError, ValueError):
        return []
    return [item for item in parsed if isinstance(item, str)] if isinstance(parsed, list) else []


def _scada_period_reports(
    archive_report: dict[str, object],
) -> list[ScadaPeriodStatusResponse]:
    raw = archive_report.get("period_reports")
    if not isinstance(raw, list):
        return []
    reports: list[ScadaPeriodStatusResponse] = []
    for item in raw:
        if not isinstance(item, dict) or not isinstance(item.get("period"), str):
            continue
        missing = item.get("missing_tags")
        reports.append(
            ScadaPeriodStatusResponse(
                period=item["period"],
                validation_status=str(item.get("validation_status", "UNKNOWN")),
                missing_tags=(
                    [str(value) for value in missing]
                    if isinstance(missing, list)
                    else []
                ),
                clean_row_count=int(item.get("clean_row_count", 0) or 0),
                out_of_period_rows=int(item.get("out_of_period_rows", 0) or 0),
            )
        )
    return reports
