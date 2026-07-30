from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from statistics import mean

from sqlalchemy import select


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import settings
from app.database.session import SessionLocal
from app.models.scada import ScadaGridSnapshot
from app.services.as_of_forecast_feature_service import (
    AsOfForecastFeatureService,
)
from app.services.frozen_snapshot_model_service import FrozenSnapshotModelService


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Backtest the frozen direct-horizon model against unseen June "
            "snapshots using cutoff-safe as-of features"
        )
    )
    parser.add_argument("--start", default="2026-06-04T00:00:00")
    parser.add_argument("--end", default="2026-06-26T12:00:00")
    parser.add_argument("--stride-hours", type=int, default=3)
    parser.add_argument("--output", help="Optional JSON report destination")
    args = parser.parse_args()
    if args.stride_hours < 1:
        raise ValueError("--stride-hours must be at least 1")

    report = audit(
        start=datetime.fromisoformat(args.start),
        end=datetime.fromisoformat(args.end),
        stride_hours=args.stride_hours,
    )
    rendered = json.dumps(report, indent=2, default=str)
    print(rendered)
    if args.output:
        destination = Path(args.output)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(rendered + "\n", encoding="utf-8")


def audit(
    *,
    start: datetime,
    end: datetime,
    stride_hours: int,
) -> dict[str, object]:
    if end < start:
        raise ValueError("Audit end must not be before start")

    model = FrozenSnapshotModelService(
        settings.FROZEN_DEMAND_MODEL_ARTIFACT_PATH
    )
    metadata = model.metadata()
    if metadata.status != "READY":
        raise RuntimeError(f"Frozen artifact is not ready: {metadata.status}")
    if (
        metadata.training_end_at is None
        or metadata.training_end_at >= datetime(2026, 6, 1)
    ):
        raise RuntimeError("Frozen artifact training overlaps the June replay")

    actual_by_hour = _actual_snapshots(start, end + timedelta(hours=6))
    feature_service = AsOfForecastFeatureService()
    errors: dict[int, dict[str, list[float] | int]] = defaultdict(
        lambda: {
            "model": [],
            "persistence": [],
            "same_hour_yesterday": [],
            "exact_matches": 0,
        }
    )
    issue_count = 0
    target_blind = True
    issue_time = start
    while issue_time <= end:
        features = feature_service.build(
            issue_time,
            source_provider="FORECAST_INTEGRITY_AUDIT",
            data_mode="HISTORICAL_REPLAY",
            include_training_rows=False,
            require_weather=False,
        )
        _, forecasts = model.predict_rows(features.inference_rows)
        forecasts_by_horizon = {
            point.horizon_hours: point for point in forecasts
        }
        for horizon, row in features.inference_rows.items():
            forecast = forecasts_by_horizon.get(horizon)
            actual = actual_by_hour.get(row.target_timestamp)
            if forecast is None or actual is None:
                continue
            model_error = forecast.forecast_demand_mw - actual
            horizon_errors = errors[horizon]
            _values(horizon_errors, "model").append(model_error)
            _values(horizon_errors, "persistence").append(
                float(row.current_demand_mw) - actual
            )
            if row.target_lag_24h_demand_mw is not None:
                _values(horizon_errors, "same_hour_yesterday").append(
                    float(row.target_lag_24h_demand_mw) - actual
                )
            if abs(model_error) < 0.01:
                horizon_errors["exact_matches"] = (
                    int(horizon_errors["exact_matches"]) + 1
                )

        if features.inference_rows and target_blind:
            original = {
                point.horizon_hours: point.forecast_demand_mw
                for point in forecasts
            }
            original_targets = {
                horizon: row.target_demand_mw
                for horizon, row in features.inference_rows.items()
            }
            try:
                for row in features.inference_rows.values():
                    row.target_demand_mw += 5000.0
                _, altered = model.predict_rows(features.inference_rows)
            finally:
                for horizon, value in original_targets.items():
                    features.inference_rows[horizon].target_demand_mw = value
            target_blind = original == {
                point.horizon_hours: point.forecast_demand_mw
                for point in altered
            }

        issue_count += 1
        issue_time += timedelta(hours=stride_hours)

    horizon_results: list[dict[str, object]] = []
    for horizon, values in sorted(errors.items()):
        model_errors = _values(values, "model")
        horizon_results.append(
            {
                "horizon_hours": horizon,
                "forecast_count": len(model_errors),
                "model": _metrics(model_errors),
                "persistence": _metrics(_values(values, "persistence")),
                "same_hour_yesterday": _metrics(
                    _values(values, "same_hour_yesterday")
                ),
                "exact_matches_within_0_01_mw": int(
                    values["exact_matches"]
                ),
            }
        )

    return {
        "status": "PASS" if target_blind else "FAIL",
        "read_only": True,
        "artifact": {
            "model_version": metadata.model_version,
            "artifact_hash": metadata.artifact_hash,
            "training_start_at": metadata.training_start_at,
            "training_end_at": metadata.training_end_at,
            "snapshot_used_for_training": metadata.snapshot_used_for_training,
            "preprocessing_refit": metadata.preprocessing_refit,
        },
        "audit_window": {
            "start": start,
            "end": end,
            "stride_hours": stride_hours,
            "issue_count": issue_count,
        },
        "target_value_blindness_check": target_blind,
        "horizons": horizon_results,
        "interpretation": (
            "Predictions are generated from cutoff-safe historical/load/weather "
            "features. Exact future target values are used only after issuance "
            "for scoring."
        ),
    }


def _actual_snapshots(
    start: datetime,
    end: datetime,
) -> dict[datetime, float]:
    with SessionLocal() as session:
        rows = list(
            session.scalars(
                select(ScadaGridSnapshot).where(
                    ScadaGridSnapshot.timestamp >= start,
                    ScadaGridSnapshot.timestamp <= end,
                )
            )
        )
    selected: dict[datetime, ScadaGridSnapshot] = {}
    for row in rows:
        if row.current_demand_mw is None:
            continue
        key = row.timestamp.replace(minute=0, second=0, microsecond=0)
        existing = selected.get(key)
        if existing is None or _snapshot_rank(row) > _snapshot_rank(existing):
            selected[key] = row
    return {
        timestamp: float(row.current_demand_mw)
        for timestamp, row in selected.items()
    }


def _snapshot_rank(row: ScadaGridSnapshot) -> tuple[int, int, float, int]:
    missing_count = len(
        [value for value in (row.missing_fields or "").split(",") if value.strip()]
    )
    complete = int(
        all(
            getattr(row, field) is not None
            for field in (
                "current_demand_mw",
                "temperature_c",
                "spinning_reserve_mw",
                "available_capacity_mw",
                "online_capacity_mw",
            )
        )
    )
    return (
        complete,
        -missing_count,
        float(row.coverage_percent or 0.0),
        int(row.id or 0),
    )


def _values(
    container: dict[str, list[float] | int],
    key: str,
) -> list[float]:
    values = container[key]
    assert isinstance(values, list)
    return values


def _metrics(errors: list[float]) -> dict[str, float] | None:
    if not errors:
        return None
    return {
        "mae_mw": round(mean(abs(value) for value in errors), 2),
        "rmse_mw": round(
            math.sqrt(mean(value * value for value in errors)),
            2,
        ),
        "bias_mw": round(mean(errors), 2),
    }


if __name__ == "__main__":
    main()
