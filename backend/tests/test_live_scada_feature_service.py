"""Feature availability gating for the isolated live-SCADA experiment.

The experiment builds frozen-model features from one immutable imported
snapshot prefix. Admitting intervals by observation timestamp alone would let a
delayed or backfilled interval enter the feature vector before it had
finalized. This is the same leakage corrected in ForecastDatasetService.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from app.schemas.live_scada_experiment import (
    ExperimentWeatherSnapshot,
    SnapshotHourlyPoint,
    SnapshotImportSummary,
)
from app.services.live_scada_feature_service import LiveScadaFeatureService


def _point(hour: int, *, demand: float, available_offset_minutes: int = 55):
    timestamp = datetime(2026, 6, 20, hour)
    return SnapshotHourlyPoint(
        timestamp=timestamp,
        available_at=timestamp + timedelta(minutes=available_offset_minutes),
        demand_mw=demand,
        generation_tra_mw=1200.0,
        spinning_reserve_mw=150.0,
        available_capacity_ta_mw=1300.0,
        temperature_c=28.0,
        quality_status="GOOD",
    )


def _summary(points: list[SnapshotHourlyPoint]) -> SnapshotImportSummary:
    return SnapshotImportSummary(
        source_filename="test.csv",
        source_path="test.csv",
        source_file_hash="0" * 64,
        source_format="csv",
        imported_at=datetime(2026, 6, 20, 7),
        hourly_series=points,
    )


def _weather() -> ExperimentWeatherSnapshot:
    return ExperimentWeatherSnapshot(
        applied_to_model=False,
        fetched_at=datetime(2026, 6, 20, 7),
        boundary_timestamp=datetime(2026, 6, 20, 6),
        response_hash="0" * 64,
    )


def test_late_finalizing_interval_is_excluded_from_features():
    points = [_point(hour, demand=800 + hour * 10) for hour in range(0, 7)]
    # Hour 5 does not finalize until well after the hour 6 boundary.
    points[5] = _point(5, demand=850, available_offset_minutes=4 * 60)

    build = LiveScadaFeatureService().build(
        _summary(points),
        inference_boundary=datetime(2026, 6, 20, 6),
        weather=_weather(),
    )

    row = build.rows[1]
    assert row.lag_1h_demand_mw is None
    assert row.lag_2h_demand_mw == 840
    assert any("had not finalized" in warning for warning in build.warnings)


def test_all_intervals_are_used_when_each_finalized_in_time():
    points = [_point(hour, demand=800 + hour * 10) for hour in range(0, 7)]

    build = LiveScadaFeatureService().build(
        _summary(points),
        inference_boundary=datetime(2026, 6, 20, 6),
        weather=_weather(),
    )

    row = build.rows[1]
    assert row.lag_1h_demand_mw == 850
    assert row.lag_2h_demand_mw == 840
    assert not any("had not finalized" in warning for warning in build.warnings)


def test_boundary_point_is_never_excluded_by_its_own_availability():
    """The boundary is an observation hour, so the cutoff is its availability.

    Comparing `available_at` against the boundary timestamp instead would drop
    the issue point itself and leave no usable feature row.
    """
    points = [_point(hour, demand=800 + hour * 10) for hour in range(0, 7)]

    build = LiveScadaFeatureService().build(
        _summary(points),
        inference_boundary=datetime(2026, 6, 20, 6),
        weather=_weather(),
    )

    assert build.issue_point.timestamp == datetime(2026, 6, 20, 6)
    assert build.rows[1].current_demand_mw == 860
