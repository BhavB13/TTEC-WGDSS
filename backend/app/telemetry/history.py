"""Load historical hourly means into the same table the live feed fills."""

from __future__ import annotations

import csv
import math
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import select

from app.models.scada import ScadaGridSnapshot
from app.telemetry.clock import TRINIDAD_TZ, to_utc_naive
from app.telemetry.fields import AVAILABLE, DEMAND, FIELDS, ONLINE, SPIN, TEMPERATURE
from app.telemetry.store import TelemetryStore

CSV_COLUMNS = {
    "demand": DEMAND,
    "temp": TEMPERATURE,
    "spin": SPIN,
    "available": AVAILABLE,
    "online": ONLINE,
}


def read_hourly_csv(path: Path) -> dict[str, dict[datetime, float]]:
    """Read ``ts`` (hour start, Trinidad time unless it has an offset) and values."""

    result: dict[str, dict[datetime, float]] = {name: {} for name in CSV_COLUMNS}
    with path.open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            hour = to_utc_naive(datetime.fromisoformat(row["ts"]), TRINIDAD_TZ)
            for name in CSV_COLUMNS:
                text = (row.get(name) or "").strip()
                if text and math.isfinite(float(text)):
                    result[name][hour] = float(text)
    return result


def import_hourly_csv(path: Path, store: TelemetryStore) -> dict[str, int]:
    data = read_hourly_csv(path)
    return {
        field: store.import_hours(field, data[column], source="hourly_csv")
        for column, field in CSV_COLUMNS.items()
        if data[column]
    }


def import_scada_snapshots(store: TelemetryStore) -> dict[str, int]:
    """Copy accepted hours from the existing trend-export import."""

    values: dict[str, dict[datetime, float]] = {name: {} for name in FIELDS}
    with store.session_factory() as session:
        rows = session.scalars(
            select(ScadaGridSnapshot).where(
                ScadaGridSnapshot.quality_status.in_(("GOOD", "USABLE_WITH_WARNING"))
            )
        )
        for row in rows:
            hour = to_utc_naive(row.timestamp, TRINIDAD_TZ)
            for name in FIELDS:
                value = getattr(row, name)
                if value is not None:
                    values[name][hour] = value
    # Export windows run up to 79 minutes, so an hour closes about an hour late.
    return {
        name: store.import_hours(name, hours, "trend_export", timedelta(hours=1))
        for name, hours in values.items()
        if hours
    }
