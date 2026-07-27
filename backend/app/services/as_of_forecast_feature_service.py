from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select

from app.core.config import settings
from app.database.session import SessionLocal
from app.models.demand_forecast import ForecastTrainingRow
from app.models.scada import ScadaGridSnapshot
from app.services.forecast_dataset_service import ForecastDatasetService


TRINIDAD_TZ = ZoneInfo("America/Port_of_Spain")


@dataclass(frozen=True)
class AsOfFeatureDiagnostics:
    status: str
    issue_time: datetime
    source_provider: str
    data_mode: str
    source_snapshot_count: int
    training_row_count: int
    inference_horizons: tuple[int, ...]
    missing_horizons: tuple[int, ...]
    latest_feature_available_at: datetime | None
    source_age_seconds: int | None
    missing_weather_fields: tuple[str, ...]
    feature_fingerprint: str
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class AsOfForecastFeatures:
    training_rows: list[ForecastTrainingRow]
    inference_rows: dict[int, ForecastTrainingRow]
    diagnostics: AsOfFeatureDiagnostics


class AsOfForecastFeatureService:
    """Canonical cutoff-safe feature entry point for replay and operational runs."""

    def __init__(self, session_factory=SessionLocal) -> None:
        self.session_factory = session_factory
        self.dataset_service = ForecastDatasetService(session_factory=session_factory)

    def build(
        self,
        issue_time: datetime,
        *,
        source_provider: str,
        data_mode: str,
        include_training_rows: bool = True,
        required_horizons: tuple[int, ...] = (1, 2, 3, 4, 5, 6),
        require_weather: bool = True,
    ) -> AsOfForecastFeatures:
        if include_training_rows:
            dataset = self.dataset_service.build_evaluation_dataset(issue_time)
            training_rows = dataset.rows
            inference_rows = dataset.inference_rows
            source_snapshots = dataset.source_snapshots
        else:
            training_rows = []
            inference_rows = self.dataset_service.build_inference_rows(
                as_of=issue_time
            )
            source_snapshots = self._source_snapshot_count(issue_time)
        warnings: list[str] = []
        missing_weather: set[str] = set()
        for horizon, row in inference_rows.items():
            available_at = row.feature_available_at or row.feature_timestamp
            if _naive(available_at) > _naive(issue_time):
                raise ValueError(
                    f"+{horizon}h feature is not available at the issue time"
                )
            if (
                row.forecast_weather_issued_at is not None
                and _naive(row.forecast_weather_issued_at) > _naive(issue_time)
            ):
                raise ValueError(
                    f"+{horizon}h weather forecast was issued after the issue time"
                )
            if row.source_quality_status.upper() != "GOOD":
                warnings.append(
                    f"+{horizon}h input quality is {row.source_quality_status}"
                )
            if require_weather:
                for field in _missing_weather_fields(row):
                    missing_weather.add(f"+{horizon}h {field}")
        missing_horizons = tuple(
            horizon for horizon in required_horizons if horizon not in inference_rows
        )
        if missing_horizons:
            warnings.append(
                "Missing required direct horizon(s): "
                + ", ".join(f"+{horizon}h" for horizon in missing_horizons)
            )
        if missing_weather:
            warnings.append(
                "Missing required weather input(s): "
                + ", ".join(sorted(missing_weather))
            )
        if not inference_rows:
            warnings.append("No complete inference boundary is available")
        available_times = [
            row.feature_available_at or row.feature_timestamp
            for row in inference_rows.values()
        ]
        latest_available_at = max(available_times, default=None)
        source_age_seconds = (
            max(
                0,
                int(
                    (
                        _naive(issue_time) - _naive(latest_available_at)
                    ).total_seconds()
                ),
            )
            if latest_available_at is not None
            else None
        )
        stale = (
            source_age_seconds is not None
            and source_age_seconds > settings.MODEL_FORECAST_STALE_AFTER_SECONDS
        )
        if stale:
            warnings.append(
                f"Latest usable feature state is {source_age_seconds} seconds old"
            )
        if not inference_rows or missing_horizons or missing_weather:
            status = "UNAVAILABLE"
        elif stale:
            status = "STALE"
        elif warnings:
            status = "READY_WITH_WARNINGS"
        else:
            status = "READY"
        fingerprint = _fingerprint(inference_rows)
        diagnostics = AsOfFeatureDiagnostics(
            status=status,
            issue_time=issue_time,
            source_provider=source_provider,
            data_mode=data_mode,
            source_snapshot_count=source_snapshots,
            training_row_count=len(training_rows),
            inference_horizons=tuple(sorted(inference_rows)),
            missing_horizons=missing_horizons,
            latest_feature_available_at=latest_available_at,
            source_age_seconds=source_age_seconds,
            missing_weather_fields=tuple(sorted(missing_weather)),
            feature_fingerprint=fingerprint,
            warnings=tuple(dict.fromkeys(warnings)),
        )
        return AsOfForecastFeatures(
            training_rows=training_rows,
            inference_rows=inference_rows,
            diagnostics=diagnostics,
        )

    def _source_snapshot_count(self, issue_time: datetime) -> int:
        with self.session_factory() as session:
            return int(
                session.scalar(
                    select(func.count(ScadaGridSnapshot.id)).where(
                        ScadaGridSnapshot.timestamp <= _naive(issue_time),
                        or_(
                            ScadaGridSnapshot.available_at.is_(None),
                            ScadaGridSnapshot.available_at <= _naive(issue_time),
                        ),
                    )
                )
                or 0
            )


def _fingerprint(rows: dict[int, ForecastTrainingRow]) -> str:
    payload = [
        {"horizon": horizon, **_fingerprint_row(row)}
        for horizon, row in sorted(rows.items())
    ]
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _naive(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(TRINIDAD_TZ).replace(tzinfo=None)


def _fingerprint_row(row: ForecastTrainingRow) -> dict[str, object]:
    ignored = {"id", "created_at"}
    payload: dict[str, object] = {}
    for column in ForecastTrainingRow.__table__.columns:
        if column.name in ignored:
            continue
        value = getattr(row, column.name)
        payload[column.name] = value.isoformat() if isinstance(value, datetime) else value
    return payload


def _missing_weather_fields(row: ForecastTrainingRow) -> tuple[str, ...]:
    required = (
        "temperature_c",
        "humidity_percent",
        "rainfall_mm_hr",
        "cloud_cover_percent",
        "wind_speed_kmh",
        "pressure_hpa",
        "forecast_temperature_c",
        "forecast_humidity_percent",
        "forecast_rainfall_mm_hr",
        "forecast_cloud_cover_percent",
        "forecast_wind_speed_kmh",
        "forecast_precipitation_probability_percent",
    )
    return tuple(field for field in required if getattr(row, field) is None)
