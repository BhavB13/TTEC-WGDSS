from __future__ import annotations

import statistics
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from app.models.demand_forecast import ForecastTrainingRow
from app.services.as_of_lookup import AsOfLookup
from app.schemas.live_scada_experiment import (
    ExperimentWeatherSnapshot,
    SnapshotHourlyPoint,
    SnapshotImportSummary,
)


FORECAST_HORIZONS = (1, 2, 3, 4, 5, 6)


@dataclass(frozen=True)
class LiveScadaFeatureBuild:
    issue_point: SnapshotHourlyPoint
    rows: dict[int, ForecastTrainingRow]
    audit_inputs: list[dict[str, object]]
    warnings: tuple[str, ...]


class LiveScadaFeatureService:
    """Build frozen-model features from one immutable imported SCADA prefix."""

    def build(
        self,
        summary: SnapshotImportSummary,
        *,
        inference_boundary: datetime,
        weather: ExperimentWeatherSnapshot,
    ) -> LiveScadaFeatureBuild:
        points = sorted(
            (
                point
                for point in summary.hourly_series
                if point.timestamp <= inference_boundary
                and point.demand_mw is not None
            ),
            key=lambda point: point.timestamp,
        )
        if not points:
            raise ValueError("No usable demand point exists at the inference boundary")
        issue_point = points[-1]
        warnings: list[str] = []

        # Feature lookups must only see intervals that had finalized by the
        # moment the boundary observation itself became available. Selecting
        # purely by observation timestamp would admit a delayed or backfilled
        # interval whose `available_at` falls after the issue point. This is the
        # same leakage corrected in ForecastDatasetService.
        #
        # The cutoff is the issue point's own `available_at`, not the boundary
        # timestamp. The boundary is an observation hour, so comparing against
        # it would exclude the issue point itself.
        issue_available_at = issue_point.available_at
        point_by_hour = AsOfLookup.at(
            points,
            cutoff=issue_available_at,
            observed_at=lambda point: point.timestamp,
            available_at=lambda point: point.available_at,
        )
        withheld_late = point_by_hour.withheld
        if withheld_late:
            warnings.append(
                f"{withheld_late} interval(s) were withheld from features "
                "because they had not finalized at the inference boundary"
            )
        if issue_point.quality_status != "GOOD":
            warnings.append(
                f"Inference boundary quality is {issue_point.quality_status}"
            )

        rows: dict[int, ForecastTrainingRow] = {}
        audit_inputs: list[dict[str, object]] = []
        current_weather = weather.current if weather.applied_to_model else None
        for horizon in FORECAST_HORIZONS:
            target = issue_point.timestamp + timedelta(hours=horizon)
            target_weather = (
                _nearest_forecast(weather.forecast, target)
                if weather.applied_to_model
                else None
            )
            row = self._row(
                point_by_hour,
                issue_point,
                target,
                horizon,
                current_weather,
                target_weather,
                weather,
            )
            rows[horizon] = row
            audit_inputs.append(
                {
                    "horizon_hours": horizon,
                    "feature_timestamp": issue_point.timestamp,
                    "feature_available_at": issue_point.available_at,
                    "forecast_timestamp": target,
                    "features": {
                        column.name: getattr(row, column.name)
                        for column in ForecastTrainingRow.__table__.columns
                        if column.name
                        not in {
                            "id",
                            "created_at",
                            "feature_timestamp",
                            "feature_observation_time",
                            "feature_available_at",
                            "horizon_hours",
                            "target_timestamp",
                            "target_observation_time",
                            "target_available_at",
                            "target_demand_mw",
                        }
                    },
                    "input_quality": row.source_quality_status,
                    "weather_applied": weather.applied_to_model,
                    "leakage_guard": (
                        "SCADA features are restricted to the imported prefix "
                        "at or before the inference boundary"
                    ),
                }
            )
        return LiveScadaFeatureBuild(
            issue_point=issue_point,
            rows=rows,
            audit_inputs=audit_inputs,
            warnings=tuple(warnings),
        )

    def _row(
        self,
        point_by_hour: AsOfLookup[SnapshotHourlyPoint],
        point: SnapshotHourlyPoint,
        target: datetime,
        horizon: int,
        weather: dict[str, object] | None,
        forecast: dict[str, object] | None,
        weather_snapshot: ExperimentWeatherSnapshot,
    ) -> ForecastTrainingRow:
        timestamp = point.timestamp
        model_timestamp = timestamp.replace(tzinfo=None)
        model_target = target.replace(tzinfo=None)
        demand = float(point.demand_mw)
        ta = point.available_capacity_ta_mw
        tra = point.generation_tra_mw
        return ForecastTrainingRow(
            feature_timestamp=model_timestamp,
            feature_observation_time=model_timestamp,
            feature_available_at=point.available_at.replace(tzinfo=None),
            horizon_hours=horizon,
            target_timestamp=model_target,
            target_observation_time=None,
            target_available_at=None,
            target_demand_mw=demand,
            current_demand_mw=demand,
            lag_1h_demand_mw=_lag(point_by_hour, timestamp, "demand_mw", 1),
            lag_2h_demand_mw=_lag(point_by_hour, timestamp, "demand_mw", 2),
            lag_3h_demand_mw=_lag(point_by_hour, timestamp, "demand_mw", 3),
            lag_6h_demand_mw=_lag(point_by_hour, timestamp, "demand_mw", 6),
            lag_24h_demand_mw=_lag(point_by_hour, timestamp, "demand_mw", 24),
            lag_48h_demand_mw=_lag(point_by_hour, timestamp, "demand_mw", 48),
            lag_168h_demand_mw=_lag(point_by_hour, timestamp, "demand_mw", 168),
            target_lag_24h_demand_mw=_target_lag(
                point_by_hour, target, timestamp, "demand_mw", 24
            ),
            target_lag_48h_demand_mw=_target_lag(
                point_by_hour, target, timestamp, "demand_mw", 48
            ),
            target_lag_168h_demand_mw=_target_lag(
                point_by_hour, target, timestamp, "demand_mw", 168
            ),
            rolling_3h_demand_mw=_rolling(
                point_by_hour, timestamp, "demand_mw", 3
            ),
            rolling_6h_demand_mw=_rolling(
                point_by_hour, timestamp, "demand_mw", 6
            ),
            rolling_12h_demand_mw=_rolling(
                point_by_hour, timestamp, "demand_mw", 12
            ),
            rolling_24h_demand_mw=_rolling(
                point_by_hour, timestamp, "demand_mw", 24
            ),
            rolling_168h_demand_mw=_rolling(
                point_by_hour, timestamp, "demand_mw", 168
            ),
            same_hour_7d_average_mw=_same_hour_average(
                point_by_hour, timestamp, "demand_mw", 7
            ),
            target_same_hour_7d_average_mw=_target_same_hour_average(
                point_by_hour, target, timestamp, "demand_mw", 7
            ),
            demand_volatility_6h_mw=_rolling_stddev(
                point_by_hour, timestamp, "demand_mw", 6
            ),
            demand_rate_1h_mw=_rate(
                point_by_hour, timestamp, "demand_mw", 1
            ),
            demand_rate_3h_mw=_rate(
                point_by_hour, timestamp, "demand_mw", 3
            ),
            demand_rate_6h_mw=_rate(
                point_by_hour, timestamp, "demand_mw", 6
            ),
            spinning_reserve_mw=point.spinning_reserve_mw,
            available_capacity_mw=ta,
            online_capacity_mw=tra,
            reserve_margin_mw=(ta - demand if ta is not None else None),
            online_spare_mw=(tra - demand if tra is not None else None),
            spinning_reserve_lag_1h_mw=_lag(
                point_by_hour, timestamp, "spinning_reserve_mw", 1
            ),
            available_capacity_lag_1h_mw=_lag(
                point_by_hour, timestamp, "available_capacity_ta_mw", 1
            ),
            online_capacity_lag_1h_mw=_lag(
                point_by_hour, timestamp, "generation_tra_mw", 1
            ),
            spinning_reserve_rate_1h_mw=_rate(
                point_by_hour, timestamp, "spinning_reserve_mw", 1
            ),
            available_capacity_rate_1h_mw=_rate(
                point_by_hour, timestamp, "available_capacity_ta_mw", 1
            ),
            online_capacity_rate_1h_mw=_rate(
                point_by_hour, timestamp, "generation_tra_mw", 1
            ),
            hour_of_day=timestamp.hour,
            day_of_week=timestamp.weekday(),
            temperature_c=(
                point.temperature_c
                if point.temperature_c is not None
                else _number(weather, "temperature_c")
            ),
            scada_temperature_c=point.temperature_c,
            temperature_lag_1h_c=_lag(
                point_by_hour, timestamp, "temperature_c", 1
            ),
            rolling_3h_temperature_c=_rolling(
                point_by_hour, timestamp, "temperature_c", 3
            ),
            temperature_rate_1h_c=_rate(
                point_by_hour, timestamp, "temperature_c", 1
            ),
            humidity_percent=_number(weather, "humidity_percent"),
            rainfall_mm_hr=_number(weather, "rainfall_mm_hr"),
            cloud_cover_percent=_number(weather, "cloud_cover_percent"),
            wind_speed_kmh=_number(weather, "wind_speed_kmh"),
            pressure_hpa=_number(weather, "pressure_hpa"),
            forecast_temperature_c=_number(forecast, "temperature_c"),
            forecast_humidity_percent=_number(
                forecast, "humidity_percent"
            ),
            forecast_rainfall_mm_hr=_number(forecast, "rainfall_mm_hr"),
            forecast_cloud_cover_percent=_number(
                forecast, "cloud_cover_percent"
            ),
            forecast_wind_speed_kmh=_number(forecast, "wind_speed_kmh"),
            forecast_precipitation_probability_percent=_number(
                forecast, "precipitation_probability_percent"
            ),
            forecast_weather_source=(
                str(forecast.get("provider_name"))
                if forecast and forecast.get("provider_name")
                else weather_snapshot.post_boundary_weather_source
            ),
            forecast_weather_issued_at=(
                weather_snapshot.fetched_at.replace(tzinfo=None)
                if weather_snapshot.applied_to_model
                else None
            ),
            source_quality_status=point.quality_status,
        )


def _value(
    points: AsOfLookup[SnapshotHourlyPoint],
    timestamp: datetime,
    field: str,
) -> float | None:
    point = points.value_at(timestamp)
    value = getattr(point, field, None) if point is not None else None
    return float(value) if value is not None else None


def _lag(
    points: AsOfLookup[SnapshotHourlyPoint],
    timestamp: datetime,
    field: str,
    hours: int,
) -> float | None:
    return _value(points, timestamp - timedelta(hours=hours), field)


def _target_lag(
    points: AsOfLookup[SnapshotHourlyPoint],
    target: datetime,
    cutoff: datetime,
    field: str,
    hours: int,
) -> float | None:
    timestamp = target - timedelta(hours=hours)
    return _value(points, timestamp, field) if timestamp <= cutoff else None


def _rolling(
    points: AsOfLookup[SnapshotHourlyPoint],
    timestamp: datetime,
    field: str,
    hours: int,
) -> float | None:
    values = [
        value
        for offset in range(hours)
        if (value := _lag(points, timestamp, field, offset)) is not None
    ]
    return sum(values) / len(values) if values else None


def _rolling_stddev(
    points: AsOfLookup[SnapshotHourlyPoint],
    timestamp: datetime,
    field: str,
    hours: int,
) -> float | None:
    values = [
        value
        for offset in range(hours)
        if (value := _lag(points, timestamp, field, offset)) is not None
    ]
    return statistics.pstdev(values) if len(values) >= 2 else None


def _rate(
    points: AsOfLookup[SnapshotHourlyPoint],
    timestamp: datetime,
    field: str,
    hours: int,
) -> float | None:
    current = _value(points, timestamp, field)
    previous = _lag(points, timestamp, field, hours)
    if current is None or previous is None:
        return None
    return (current - previous) / hours


def _same_hour_average(
    points: AsOfLookup[SnapshotHourlyPoint],
    timestamp: datetime,
    field: str,
    days: int,
) -> float | None:
    values = [
        value
        for day in range(1, days + 1)
        if (value := _lag(points, timestamp, field, day * 24)) is not None
    ]
    return sum(values) / len(values) if values else None


def _target_same_hour_average(
    points: AsOfLookup[SnapshotHourlyPoint],
    target: datetime,
    cutoff: datetime,
    field: str,
    days: int,
) -> float | None:
    values = []
    for day in range(1, days + 1):
        timestamp = target - timedelta(days=day)
        if timestamp > cutoff:
            continue
        value = _value(points, timestamp, field)
        if value is not None:
            values.append(value)
    return sum(values) / len(values) if values else None


def _number(item: dict[str, object] | None, field: str) -> float | None:
    if not item:
        return None
    value = item.get(field)
    return float(value) if isinstance(value, (int, float)) else None


def _timestamp(item: dict[str, object]) -> datetime | None:
    value = (
        item.get("forecast_timestamp")
        or item.get("timestamp")
        or item.get("time")
    )
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _nearest_forecast(
    items: list[dict[str, object]],
    target: datetime,
) -> dict[str, object] | None:
    candidates = [
        (abs((timestamp - target).total_seconds()), item)
        for item in items
        if (timestamp := _timestamp(item)) is not None
    ]
    if not candidates:
        return None
    distance, item = min(candidates, key=lambda pair: pair[0])
    return item if distance <= 90 * 60 else None
