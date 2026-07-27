from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from app.models.demand_forecast import ForecastTrainingRow
from app.services.as_of_forecast_feature_service import AsOfForecastFeatureService


def _row(issue: datetime, horizon: int = 1) -> ForecastTrainingRow:
    return ForecastTrainingRow(
        feature_timestamp=issue,
        feature_available_at=issue,
        horizon_hours=horizon,
        target_timestamp=issue + timedelta(hours=horizon),
        target_demand_mw=1010.0,
        current_demand_mw=1000.0,
        hour_of_day=issue.hour,
        day_of_week=issue.weekday(),
        temperature_c=29.0,
        humidity_percent=75.0,
        rainfall_mm_hr=0.2,
        cloud_cover_percent=60.0,
        wind_speed_kmh=18.0,
        pressure_hpa=1012.0,
        forecast_temperature_c=30.0,
        forecast_humidity_percent=73.0,
        forecast_rainfall_mm_hr=0.4,
        forecast_cloud_cover_percent=70.0,
        forecast_wind_speed_kmh=20.0,
        forecast_precipitation_probability_percent=55.0,
        forecast_weather_issued_at=issue,
        source_quality_status="GOOD",
    )


def test_as_of_features_are_deterministic_and_provenanced():
    issue = datetime(2026, 6, 20, 2)
    rows = {horizon: _row(issue, horizon) for horizon in range(1, 7)}
    service = AsOfForecastFeatureService()
    service.dataset_service = SimpleNamespace(
        build_evaluation_dataset=lambda _issue: SimpleNamespace(
            rows=list(rows.values()),
            inference_rows=rows,
            source_snapshots=42,
        )
    )

    first = service.build(
        issue,
        source_provider="SCADA_ARCHIVE",
        data_mode="HISTORICAL_REPLAY",
    )
    second = service.build(
        issue,
        source_provider="SCADA_ARCHIVE",
        data_mode="HISTORICAL_REPLAY",
    )

    assert first.diagnostics.status == "READY"
    assert first.diagnostics.feature_fingerprint == second.diagnostics.feature_fingerprint
    assert first.diagnostics.inference_horizons == (1, 2, 3, 4, 5, 6)
    assert first.diagnostics.missing_horizons == ()
    assert first.diagnostics.missing_weather_fields == ()
    assert first.diagnostics.source_provider == "SCADA_ARCHIVE"

    imported = service.build(
        issue,
        source_provider="BATCH_EXPORT",
        data_mode="BATCH_SCADA_EXPORT",
    )
    assert (
        imported.diagnostics.feature_fingerprint
        == first.diagnostics.feature_fingerprint
    )
    assert imported.inference_rows == first.inference_rows


def test_as_of_features_reject_future_available_data():
    issue = datetime(2026, 6, 20, 2)
    row = _row(issue)
    row.feature_available_at = issue + timedelta(minutes=1)
    service = AsOfForecastFeatureService()
    service.dataset_service = SimpleNamespace(
        build_evaluation_dataset=lambda _issue: SimpleNamespace(
            rows=[],
            inference_rows={1: row},
            source_snapshots=1,
        )
    )

    with pytest.raises(ValueError, match="not available"):
        service.build(
            issue,
            source_provider="SCADA_ARCHIVE",
            data_mode="HISTORICAL_REPLAY",
            required_horizons=(1,),
        )


def test_feature_fingerprint_changes_when_weather_input_changes():
    issue = datetime(2026, 6, 20, 2)
    row = _row(issue)
    service = AsOfForecastFeatureService()
    service.dataset_service = SimpleNamespace(
        build_evaluation_dataset=lambda _issue: SimpleNamespace(
            rows=[],
            inference_rows={1: row},
            source_snapshots=1,
        )
    )
    first = service.build(
        issue,
        source_provider="SCADA_ARCHIVE",
        data_mode="HISTORICAL_REPLAY",
        required_horizons=(1,),
    )
    row.humidity_percent = 82.0
    second = service.build(
        issue,
        source_provider="SCADA_ARCHIVE",
        data_mode="HISTORICAL_REPLAY",
        required_horizons=(1,),
    )

    assert first.diagnostics.feature_fingerprint != second.diagnostics.feature_fingerprint


def test_missing_weather_fails_closed_with_explicit_diagnostic():
    issue = datetime(2026, 6, 20, 2)
    row = _row(issue)
    row.forecast_cloud_cover_percent = None
    service = AsOfForecastFeatureService()
    service.dataset_service = SimpleNamespace(
        build_evaluation_dataset=lambda _issue: SimpleNamespace(
            rows=[],
            inference_rows={1: row},
            source_snapshots=1,
        )
    )

    result = service.build(
        issue,
        source_provider="SCADA_ARCHIVE",
        data_mode="HISTORICAL_REPLAY",
        required_horizons=(1,),
    )

    assert result.diagnostics.status == "UNAVAILABLE"
    assert result.diagnostics.missing_weather_fields == (
        "+1h forecast_cloud_cover_percent",
    )
