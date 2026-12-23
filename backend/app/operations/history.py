"""Past days, shown beside what WGDSS predicted at the time."""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, time, timedelta

from sqlalchemy import select

from app.models.forecasting import LoadForecastRun
from app.models.telemetry import TelemetryHourly
from app.operations.plan import PlanStore, actions_of
from app.telemetry.clock import TRINIDAD_TZ, to_local, to_utc_naive
from app.telemetry.fields import DEMAND, FIELDS
from app.telemetry.store import TelemetryStore

STEP = timedelta(minutes=5)
MIN_REPLAY_HOURS = 20
USABLE = ("GOOD", "UNCERTAIN")


def day_bounds(day: date) -> tuple[datetime, datetime]:
    start = to_utc_naive(datetime.combine(day, time()), TRINIDAD_TZ)
    return start, start + timedelta(days=1)


def stored_days(store: TelemetryStore) -> dict[date, int]:
    """Every day with demand, and how many of its hours are known."""

    with store.session_factory() as session:
        hours = session.scalars(
            select(TelemetryHourly.hour_start).where(
                TelemetryHourly.field == DEMAND, TelemetryHourly.value.is_not(None)
            )
        )
        return dict(sorted(Counter(to_local(hour).date() for hour in hours).items()))


def replay_day(store: TelemetryStore, today: date) -> date | None:
    """The newest earlier day complete enough to stand in while SCADA is down."""

    days = stored_days(store)
    return max(
        (day for day, hours in days.items() if day < today and hours >= MIN_REPLAY_HOURS),
        default=None,
    )


def day_record(store: TelemetryStore, day: date) -> dict[str, object] | None:
    start, end = day_bounds(day)
    fields = {}
    for name in FIELDS:
        readings = [
            (row.observed_at, row.value)
            for row in store.readings(name, start, end)
            if row.value is not None and row.status in USABLE and row.observed_at < end
        ]
        if readings:
            # The last reading in each five minutes. The peak is kept separately
            # so thinning cannot hide it.
            thinned = {(at - start) // STEP: (at, value) for at, value in readings}
            points, detail = [thinned[key] for key in sorted(thinned)], "minutes"
        else:
            points = [
                (row.hour_start, row.value)
                for row in store.hourly(name, start, end)
                if row.value is not None and row.hour_start < end
            ]
            readings, detail = points, "hours"
        if points:
            top = max(readings, key=lambda item: item[1])
            fields[name] = {
                "detail": detail,
                "points": [{"at": to_local(at), "value": round(v, 2)} for at, v in points],
                "highest": {"at": to_local(top[0]), "value": round(top[1], 2)},
            }
    hourly = [
        {"at": to_local(row.hour_start), "value": round(row.value, 1)}
        for row in store.hourly(DEMAND, start, end)
        if row.value is not None and row.hour_start < end
    ]
    if not fields:
        return None
    with store.session_factory() as session:
        runs = list(
            session.scalars(
                select(LoadForecastRun)
                .where(
                    LoadForecastRun.created_at >= start - timedelta(hours=2),
                    LoadForecastRun.created_at < end,
                )
                .order_by(LoadForecastRun.created_at, LoadForecastRun.id)
            )
        )
    # The last forecast of the night before covers the first minutes of the day.
    night_before = [run for run in runs if run.created_at < start][-1:]
    runs = night_before + [run for run in runs if run.created_at >= start]
    return {
        "day": day,
        "fields": fields,
        "hourly_demand": hourly,
        "forecasts": [
            {
                "made_at": to_local(run.created_at),
                "weather_used": run.weather_used,
                "hours": [
                    {
                        "at": to_local(point.target_hour),
                        "expected_mw": point.expected_mw,
                        "lower_mw": point.lower_mw,
                        "upper_mw": point.upper_mw,
                    }
                    for point in run.points
                ],
            }
            for run in runs
        ],
        "plans": [
            {
                "saved_at": to_local(plan.saved_at),
                "author": plan.author,
                "note": plan.note,
                "actions": [
                    {
                        "block_id": item.block_id,
                        "units": item.units,
                        "start_at": to_local(item.start_at),
                    }
                    for item in actions_of(plan)
                ],
            }
            for plan in PlanStore(store.session_factory).between(start, end)
        ],
    }
