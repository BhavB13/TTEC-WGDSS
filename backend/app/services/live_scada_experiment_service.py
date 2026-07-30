from __future__ import annotations

import hashlib
import json
import math
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.core.config import settings
from app.providers.excel_snapshot_scada_provider import (
    ExcelSnapshotScadaProvider,
    TRINIDAD_TZ,
)
from app.schemas.live_scada_experiment import (
    ExperimentWeatherSnapshot,
    ExperimentalForecastPoint,
    ExperimentalRiskPoint,
    ExperimentalSessionArtifacts,
    ForecastAccuracyPoint,
    ForecastAccuracySummary,
    LiveScadaEvaluationContext,
    LiveScadaExperimentStatus,
    LiveScadaTestSession,
)
from app.services.frozen_snapshot_model_service import FrozenSnapshotModelService
from app.services.live_scada_feature_service import LiveScadaFeatureService
from app.services.weather_service import WeatherService


class LiveScadaSessionRepository:
    def __init__(self, root: str | Path | None = None) -> None:
        configured = root or settings.LIVE_SCADA_SESSION_ROOT
        path = Path(configured)
        self.root = path if path.is_absolute() else Path.cwd() / path

    def save(
        self,
        session: LiveScadaTestSession,
        raw_rows: list[dict[str, object]],
        cleaned_rows: list[dict[str, object]],
        source_path: str | Path | None = None,
    ) -> LiveScadaTestSession:
        session_dir = self.root / session.session_id
        session_dir.mkdir(parents=True, exist_ok=False)
        archived_source: str | None = None
        if source_path is not None:
            source = Path(source_path)
            target = session_dir / f"source_snapshot{source.suffix.lower()}"
            shutil.copy2(source, target)
            if _sha256_file(target) != session.source.source_file_hash:
                shutil.rmtree(session_dir)
                raise RuntimeError("Archived source hash differs from imported source")
            archived_source = str(target)
        paths = ExperimentalSessionArtifacts(
            manifest_path=str(session_dir / "manifest.json"),
            raw_audit_path=str(session_dir / "raw_records.jsonl"),
            cleaned_audit_path=str(session_dir / "cleaned_records.jsonl"),
            weather_snapshot_path=str(session_dir / "weather_snapshot.json"),
            test_report_path=str(session_dir / "TEST_REPORT.md"),
            source_snapshot_path=archived_source,
        )
        session.artifacts = paths
        _write_jsonl(Path(paths.raw_audit_path), raw_rows)
        _write_jsonl(Path(paths.cleaned_audit_path), cleaned_rows)
        _write_json(Path(paths.weather_snapshot_path), session.weather.model_dump(mode="json"))
        _write_json(Path(paths.manifest_path), session.model_dump(mode="json"))
        Path(paths.test_report_path).write_text(_report(session), encoding="utf-8")
        (self.root / "latest").write_text(session.session_id, encoding="ascii")
        return session

    def latest(self) -> LiveScadaTestSession | None:
        marker = self.root / "latest"
        if not marker.is_file():
            return None
        manifest = self.root / marker.read_text(encoding="ascii").strip() / "manifest.json"
        if not manifest.is_file():
            return None
        return LiveScadaTestSession.model_validate_json(
            manifest.read_text(encoding="utf-8")
        )


class LiveScadaExperimentService:
    def __init__(
        self,
        *,
        source_path: str | Path | None = None,
        weather_service: WeatherService | None = None,
        repository: LiveScadaSessionRepository | None = None,
        model_service: FrozenSnapshotModelService | None = None,
    ) -> None:
        self.source_path = Path(source_path or settings.LIVE_SCADA_SNAPSHOT_PATH)
        self.weather_service = weather_service or WeatherService()
        self.repository = repository or LiveScadaSessionRepository()
        artifact_path = (
            settings.LIVE_SCADA_MODEL_ARTIFACT_PATH.strip()
            or settings.FROZEN_DEMAND_MODEL_ARTIFACT_PATH.strip()
        )
        self.model_service = model_service or FrozenSnapshotModelService(
            artifact_path or None
        )
        self.feature_service = LiveScadaFeatureService()

    def status(self) -> LiveScadaExperimentStatus:
        latest = self.repository.latest()
        configured = bool(str(self.source_path)) and self.source_path.is_file()
        return LiveScadaExperimentStatus(
            enabled=True,
            configured_source=configured,
            source_path=self.source_path.name if configured else None,
            latest_session_id=latest.session_id if latest else None,
            latest_available_timestamp=(
                latest.source.latest_valid_timestamp if latest else None
            ),
            message=(
                "Static SCADA snapshot is configured"
                if configured
                else "Set LIVE_SCADA_SNAPSHOT_PATH to run the experiment"
            ),
        )

    async def run(
        self,
        *,
        source_path: str | Path | None = None,
        source_name: str | None = None,
        use_weather: bool = True,
        evaluation_mode: str = "LATEST_AS_LIVE",
        holdout_hours: int = 6,
    ) -> LiveScadaTestSession:
        active_source = Path(source_path) if source_path is not None else self.source_path
        provider = ExcelSnapshotScadaProvider(
            active_source,
            source_name=source_name,
        )
        imported = provider.load_snapshot()
        source_boundary = imported.summary.latest_valid_timestamp
        if source_boundary is None:
            raise ValueError("Snapshot has no usable common timestamp boundary")
        boundary, withheld = self._inference_boundary(
            imported.summary,
            evaluation_mode=evaluation_mode,
            holdout_hours=holdout_hours,
        )
        weather = await self._weather_snapshot(
            boundary,
            requested=use_weather,
            retrospective=evaluation_mode == "HOLDOUT_REPLAY",
        )
        features = self.feature_service.build(
            imported.summary,
            inference_boundary=boundary,
            weather=weather,
        )
        model, forecasts = self.model_service.predict_rows(features.rows)
        for forecast in forecasts:
            if forecast.forecast_timestamp.tzinfo is None:
                forecast.forecast_timestamp = forecast.forecast_timestamp.replace(
                    tzinfo=TRINIDAD_TZ
                )
        if weather.applied_to_model:
            for forecast in forecasts:
                forecast.reasons.append(
                    "Trinidad and Tobago demand-exposure weighted weather "
                    "was included"
                )
        references = self._reference_forecasts(
            features.issue_point,
            features.audit_inputs,
        )
        risk = self._risk(forecasts or references, features.issue_point)
        accuracy = self._accuracy(
            forecasts,
            imported.summary,
            evaluation_mode=evaluation_mode,
        )
        warnings = (
            list(imported.summary.warnings)
            + list(model.warnings)
            + list(weather.warnings)
            + list(features.warnings)
        )
        if not forecasts:
            warnings.append(
                "Generation-need probability is unavailable because no approved "
                "frozen fitted model artifact is configured."
            )
        label = (
            "HOLDOUT ACCURACY REPLAY"
            if evaluation_mode == "HOLDOUT_REPLAY"
            else "SIMULATED LIVE IMPORT"
        )
        session = LiveScadaTestSession(
            session_id=f"{boundary:%Y%m%dT%H%M}-{uuid4().hex[:10]}",
            experiment_label=f"EXPERIMENTAL - {label}",
            created_at=datetime.now(TRINIDAD_TZ),
            source=imported.summary,
            inference_snapshot=features.issue_point,
            evaluation=LiveScadaEvaluationContext(
                mode=evaluation_mode,
                holdout_hours=(
                    holdout_hours if evaluation_mode == "HOLDOUT_REPLAY" else 0
                ),
                inference_boundary=features.issue_point.timestamp,
                source_latest_timestamp=source_boundary,
                withheld_actual_hours=withheld,
                label=label,
            ),
            accuracy=accuracy,
            model=model,
            weather=weather,
            model_inputs=features.audit_inputs,
            forecasts=forecasts,
            reference_forecasts=references,
            risk=risk,
            validation_warnings=warnings,
            processing_metadata={
                "database_writes": 0,
                "source_mutated": False,
                "weather_boundary_policy": (
                    "SCADA temperature at/before boundary; weighted provider "
                    "weather is used only when time-aligned and leakage-safe"
                ),
                "training_policy_verified": model.status in {
                    "READY",
                    "NO_FROZEN_MODEL_ARTIFACT",
                },
                "static_snapshot_accuracy_limitation": (
                    accuracy.message
                ),
                "snapshot_age_seconds": max(
                    0.0,
                    (
                        datetime.now(TRINIDAD_TZ)
                        - source_boundary
                    ).total_seconds(),
                ),
                "freshness_status": "IMPORTED_SNAPSHOT",
                "data_mode": label,
                "weather_requested": use_weather,
                "weather_applied_to_model": weather.applied_to_model,
                "normal_database_writes": 0,
            },
        )
        return self.repository.save(
            session,
            imported.raw_audit_rows,
            imported.cleaned_audit_rows,
            active_source,
        )

    async def _weather_snapshot(
        self,
        boundary: datetime,
        *,
        requested: bool,
        retrospective: bool,
    ) -> ExperimentWeatherSnapshot:
        warnings: list[str] = []
        current: dict[str, object] | None = None
        forecast: list[dict[str, object]] = []
        fetched_at = datetime.now(TRINIDAD_TZ)
        if requested:
            try:
                current = await self.weather_service.get_current_weather(
                    settings.DEFAULT_LATITUDE, settings.DEFAULT_LONGITUDE, True
                )
                forecast = await self.weather_service.get_forecast(
                    settings.DEFAULT_LATITUDE,
                    settings.DEFAULT_LONGITUDE,
                    2,
                    True,
                )
            except Exception as exc:
                warnings.append(
                    f"Weather fetch failed: {type(exc).__name__}: {exc}"
                )
        applied = False
        alignment_status = "DISABLED"
        if requested and current is not None and forecast:
            current_timestamp = _item_timestamp(current)
            targets = [boundary + timedelta(hours=hour) for hour in range(1, 7)]
            forecast_aligned = all(
                _nearest_forecast(forecast, target, max_minutes=90) is not None
                for target in targets
            )
            current_aligned = (
                current_timestamp is not None
                and abs((current_timestamp - boundary).total_seconds()) <= 3 * 3600
            )
            if retrospective:
                alignment_status = "EXCLUDED_RETROSPECTIVE_LEAKAGE_GUARD"
                warnings.append(
                    "Live weather was not applied to the retrospective holdout "
                    "because it was fetched after the inference cutoff"
                )
            elif current_aligned and forecast_aligned:
                alignment_status = "ALIGNED"
                applied = True
            else:
                alignment_status = "SOURCE_TIME_MISMATCH"
                warnings.append(
                    "Weighted live weather was captured for audit but not applied "
                    "because it does not align with the imported SCADA boundary"
                )
        elif requested:
            alignment_status = "UNAVAILABLE"
            warnings.append("Weighted Trinidad weather is unavailable for this run")
        payload = {"current": current, "forecast": forecast}
        response_hash = hashlib.sha256(
            json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()
        providers = sorted(
            {
                str(item.get("provider_name"))
                for item in forecast
                if item.get("provider_name")
            }
        )
        aggregate = (
            current.get("weather_aggregation")
            if isinstance(current, dict)
            and isinstance(current.get("weather_aggregation"), dict)
            else None
        )
        return ExperimentWeatherSnapshot(
            fetched_at=fetched_at,
            boundary_timestamp=boundary,
            requested=requested,
            applied_to_model=applied,
            alignment_status=alignment_status,
            current=current,
            forecast=forecast,
            post_boundary_weather_source=", ".join(providers) or None,
            provider_names=providers,
            aggregation_label=(
                str(aggregate.get("label")) if aggregate else None
            ),
            response_hash=response_hash,
            warnings=warnings,
        )

    @staticmethod
    def _reference_forecasts(
        issue_point,
        model_inputs,
    ) -> list[ExperimentalForecastPoint]:
        if issue_point.demand_mw is None:
            return []
        return [
            ExperimentalForecastPoint(
                horizon_hours=int(item["horizon_hours"]),
                forecast_timestamp=item["forecast_timestamp"],
                forecast_demand_mw=round(issue_point.demand_mw, 2),
                uncertainty_mw=0.0,
                lower_bound_mw=round(issue_point.demand_mw, 2),
                upper_bound_mw=round(issue_point.demand_mw, 2),
                model_name="Persistence reference",
                model_version="reference-v1",
                status="REFERENCE_ONLY",
                input_quality=str(item["input_quality"]),
                reasons=["Current demand held constant; not an ML forecast"],
            )
            for item in model_inputs
        ]

    @staticmethod
    def _risk(forecasts, issue_point) -> list[ExperimentalRiskPoint]:
        generation = issue_point.generation_tra_mw
        results: list[ExperimentalRiskPoint] = []
        for forecast in forecasts:
            probability = None
            if generation is not None and forecast.uncertainty_mw > 0:
                threshold = generation - settings.CAPACITY_RISK_REQUIRED_RESERVE_MW
                z = (threshold - forecast.forecast_demand_mw) / forecast.uncertainty_mw
                probability = 1.0 - 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))
            level = (
                "UNAVAILABLE"
                if probability is None
                else "HIGH" if probability > 0.65 else "MEDIUM" if probability >= 0.30 else "LOW"
            )
            results.append(
                ExperimentalRiskPoint(
                    horizon_hours=forecast.horizon_hours,
                    forecast_timestamp=forecast.forecast_timestamp,
                    generation_tra_mw=generation,
                    forecast_demand_mw=forecast.forecast_demand_mw,
                    projected_tra_minus_demand_mw=(
                        round(generation - forecast.forecast_demand_mw, 2)
                        if generation is not None
                        else None
                    ),
                    required_reserve_mw=settings.CAPACITY_RISK_REQUIRED_RESERVE_MW,
                    generation_need_probability=(
                        round(probability, 4) if probability is not None else None
                    ),
                    risk_level=level,
                    status="CALCULATED" if probability is not None else "UNAVAILABLE",
                    reasons=[
                        "TRA held at the accepted inference-boundary value",
                        "No imported future TRA is used in the risk calculation",
                    ],
                )
            )
        return results

    @staticmethod
    def _inference_boundary(
        summary,
        *,
        evaluation_mode: str,
        holdout_hours: int,
    ) -> tuple[datetime, int]:
        if evaluation_mode not in {"LATEST_AS_LIVE", "HOLDOUT_REPLAY"}:
            raise ValueError("Unsupported SCADA test evaluation mode")
        usable = sorted(
            (
                point
                for point in summary.hourly_series
                if point.demand_mw is not None
                and point.generation_tra_mw is not None
            ),
            key=lambda point: point.timestamp,
        )
        if not usable:
            raise ValueError("Snapshot has no aligned demand and TRA observations")
        if evaluation_mode == "LATEST_AS_LIVE":
            return usable[-1].timestamp, 0
        if holdout_hours < 1 or holdout_hours > 24:
            raise ValueError("Holdout hours must be between 1 and 24")
        if len(usable) <= holdout_hours:
            raise ValueError(
                f"Holdout accuracy needs more than {holdout_hours} usable hourly rows"
            )
        point = usable[-(holdout_hours + 1)]
        withheld = sum(item.timestamp > point.timestamp for item in usable)
        return point.timestamp, withheld

    @staticmethod
    def _accuracy(
        forecasts: list[ExperimentalForecastPoint],
        summary,
        *,
        evaluation_mode: str,
    ) -> ForecastAccuracySummary:
        actual_by_hour = {
            point.timestamp: float(point.demand_mw)
            for point in summary.hourly_series
            if point.demand_mw is not None
        }
        points: list[ForecastAccuracyPoint] = []
        for forecast in forecasts:
            actual = actual_by_hour.get(forecast.forecast_timestamp)
            if actual is None:
                continue
            error = forecast.forecast_demand_mw - actual
            points.append(
                ForecastAccuracyPoint(
                    horizon_hours=forecast.horizon_hours,
                    timestamp=forecast.forecast_timestamp,
                    predicted_demand_mw=forecast.forecast_demand_mw,
                    actual_demand_mw=round(actual, 2),
                    error_mw=round(error, 2),
                    absolute_error_mw=round(abs(error), 2),
                    absolute_percentage_error=(
                        round(abs(error) / actual * 100.0, 3)
                        if actual > 0
                        else None
                    ),
                )
            )
        if not points:
            return ForecastAccuracySummary(
                status=(
                    "PENDING"
                    if evaluation_mode == "LATEST_AS_LIVE"
                    else "UNAVAILABLE"
                ),
                message=(
                    "Import later actual SCADA values to score this live issue"
                    if evaluation_mode == "LATEST_AS_LIVE"
                    else "The withheld tail does not contain matching hourly actuals"
                ),
            )
        errors = [point.error_mw for point in points]
        percentages = [
            point.absolute_percentage_error
            for point in points
            if point.absolute_percentage_error is not None
        ]
        return ForecastAccuracySummary(
            status="AVAILABLE" if len(points) == len(forecasts) else "PARTIAL",
            sample_count=len(points),
            mae_mw=round(
                sum(abs(value) for value in errors) / len(errors),
                3,
            ),
            rmse_mw=round(
                math.sqrt(sum(value**2 for value in errors) / len(errors)),
                3,
            ),
            mape_percent=(
                round(sum(percentages) / len(percentages), 3)
                if percentages
                else None
            ),
            points=points,
            message=(
                "Scored strictly against imported rows withheld after the "
                "simulated-live inference boundary"
            ),
        )


def _item_timestamp(item: dict[str, Any]) -> datetime | None:
    value = item.get("forecast_timestamp") or item.get("timestamp") or item.get("time")
    if isinstance(value, datetime):
        return (
            value.replace(tzinfo=TRINIDAD_TZ)
            if value.tzinfo is None
            else value.astimezone(TRINIDAD_TZ)
        )
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.replace(tzinfo=TRINIDAD_TZ) if parsed.tzinfo is None else parsed.astimezone(TRINIDAD_TZ)
    except ValueError:
        return None


def _nearest_forecast(
    items: list[dict[str, object]],
    target: datetime,
    *,
    max_minutes: int | None = None,
) -> dict[str, object] | None:
    candidates = [(abs((timestamp - target).total_seconds()), item) for item in items if (timestamp := _item_timestamp(item)) is not None]
    if not candidates:
        return None
    distance, item = min(candidates, key=lambda pair: pair[0])
    if max_minutes is not None and distance > max_minutes * 60:
        return None
    return item


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, default=str), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, object]]) -> None:
    path.write_text(
        "".join(json.dumps(row, default=str) + "\n" for row in rows),
        encoding="utf-8",
    )


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _report(session: LiveScadaTestSession) -> str:
    source = session.source
    return f"""# Live SCADA Snapshot Test Report

## Scope

This is an experimental, read-only imported snapshot test. The file is replayed
as simulated-live data; it does not connect to live SCADA and cannot control
generation equipment.

## Import

- Session: `{session.session_id}`
- Source: `{source.source_filename}`
- SHA-256: `{source.source_file_hash}`
- Available range: `{source.available_start}` to `{source.available_end}`
- Common valid boundary: `{source.latest_valid_timestamp}`
- Inference boundary: `{session.evaluation.inference_boundary if session.evaluation else "Unavailable"}`
- Evaluation mode: `{session.evaluation.mode if session.evaluation else "Legacy session"}`
- Raw / cleaned records: {source.raw_record_count} / {source.cleaned_record_count}
- Missing required variables: {", ".join(source.missing_required_variables) or "None"}

## Model

- Status: `{session.model.status}`
- Version: `{session.model.model_version or "Unavailable"}`
- Training policy: October-May only; June and this July snapshot excluded
- Preprocessing refit: `{session.model.preprocessing_refit}`
- Model forecasts: {len(session.forecasts)}
- Reference-only forecasts: {len(session.reference_forecasts)}

## Weather

- Fetched at: `{session.weather.fetched_at}`
- Response SHA-256: `{session.weather.response_hash}`
- Post-boundary source: `{session.weather.post_boundary_weather_source or "Unavailable"}`
- Requested / applied: `{session.weather.requested}` / `{session.weather.applied_to_model}`
- Alignment: `{session.weather.alignment_status}`

## Accuracy

- Status: `{session.accuracy.status}`
- Samples: {session.accuracy.sample_count}
- MAE: `{session.accuracy.mae_mw if session.accuracy.mae_mw is not None else "Pending"}`
- RMSE: `{session.accuracy.rmse_mw if session.accuracy.rmse_mw is not None else "Pending"}`
- MAPE: `{session.accuracy.mape_percent if session.accuracy.mape_percent is not None else "Pending"}`
- Interpretation: {session.accuracy.message}

## Quality and limitations

{chr(10).join(f"- {warning}" for warning in session.validation_warnings)}

Latest-as-live sessions require later SCADA actuals for scoring. Holdout sessions
score only against rows withheld after the inference boundary; they do not train,
refit, or tune the frozen model.
"""
