"""What is known about a target hour when demand is known up to ``gap`` hours before.

``gap`` is the distance from the newest complete demand hour to the target. At
14:20 the newest complete hour is 13:00, so 15:00 has a gap of 2. When SCADA is
an hour late the gap is one larger, and the model trained for that gap is used.
Nothing newer than ``target - gap`` may enter a feature, except weather
forecasts and the calendar.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.forecasting.dataset import Frame

# Four weeks of same-weekday history, plus room for a missing week.
HISTORY_HOURS = 24 * 36


def shift(values: np.ndarray, hours: int) -> np.ndarray:
    """The value ``hours`` earlier."""

    if hours == 0:
        return values.copy()
    result = np.full(len(values), np.nan)
    if hours < len(values):
        result[hours:] = values[:-hours]
    return result


def mean_of(columns) -> np.ndarray:
    """Mean of what is known. All missing stays missing."""

    values = np.stack(list(columns))
    known = np.isfinite(values)
    count = known.sum(0)
    total = np.where(known, values, 0.0).sum(0)
    return np.divide(total, count, out=np.full(values.shape[1], np.nan), where=count > 0)


def usual_demand(frame: Frame, days: int = 7) -> np.ndarray:
    """Mean of the same hour on earlier ordinary days. The model's anchor.

    With gaps over 24 hours yesterday is partly unknown; see ``features_for``.
    """

    ordinary = np.where(frame.holiday == 1, np.nan, frame.demand)
    return mean_of(shift(ordinary, 24 * day) for day in range(1, days + 1))


@dataclass
class Features:
    names: list[str]
    numbers: np.ndarray  # [hour, feature], NaN where unknown
    by_hour: np.ndarray  # signals whose effect depends on the time of day
    hour_of_day: np.ndarray
    weekday: np.ndarray
    anchor: np.ndarray


def features_for(frame: Frame, gap: int, *, with_weather: bool) -> Features:
    if gap < 1:
        raise ValueError("gap must be at least one hour")
    demand, holiday = frame.demand, frame.holiday
    ordinary = np.where(holiday == 1, np.nan, demand)
    first_day = 1 if gap <= 24 else 2  # yesterday's same hour may not exist yet

    def known(values: np.ndarray, extra: int = 0) -> np.ndarray:
        return shift(values, gap + extra)

    anchor = mean_of(shift(ordinary, 24 * day) for day in range(first_day, first_day + 7))
    monthly = mean_of(shift(ordinary, 168 * week) for week in range(1, 5))
    # How far recent hours ran from what was usual for them at the time.
    unusual = demand - usual_demand(frame)
    unusual_monthly = demand - monthly
    unusual_day = mean_of(known(unusual, k) for k in range(24))
    angle = 2 * np.pi * frame.hour_of_day / 24

    columns: dict[str, np.ndarray] = {}
    for k in range(4):
        columns[f"demand_{k}"] = known(demand, k)
    for day in (1, 2, 3, 7, 14):
        if 24 * day >= gap:
            columns[f"same_hour_{day}d"] = shift(demand, 24 * day)
    columns["usual"], columns["usual_monthly"] = anchor, monthly
    for k in range(3):
        columns[f"unusual_{k}"] = known(unusual, k)
        columns[f"unusual_monthly_{k}"] = known(unusual_monthly, k)
    columns["unusual_day"] = unusual_day
    for k in (1, 2):
        columns[f"sin_{k}"], columns[f"cos_{k}"] = np.sin(k * angle), np.cos(k * angle)
    columns["holiday"] = holiday
    columns["holiday_now"] = known(holiday)
    columns["holiday_yesterday"] = shift(holiday, 24)

    by_hour = [
        holiday,
        known(unusual) / 50,
        unusual_day / 50,
        known(unusual_monthly) / 50,
        ((frame.weekday >= 5) | (holiday == 1)).astype(float),
        (monthly - anchor) / 50,
        shift(holiday, 24),
        (frame.weekday == 0).astype(float),
        (frame.weekday == 6).astype(float),
    ]
    if with_weather:
        warmth = frame.area("temperature_c")
        sunshine, rain = frame.area("sunshine_wm2"), frame.area("rain_mm")
        warmer = warmth - mean_of(shift(warmth, 24 * day) for day in range(1, 8))
        sunnier = sunshine - mean_of(shift(sunshine, 24 * day) for day in range(1, 8))
        # The newest gap between the SCADA sensor and the forecast.
        sensor_offset = known(frame.temperature - warmth)
        columns.update(
            temperature=warmth,
            temperature_now=known(warmth),
            warmer_than_week=warmer,
            temperature_3h=mean_of(shift(warmth, k) for k in range(3)),
            temperature_24h=mean_of(shift(warmth, k) for k in range(24)),
            humidity=frame.area("humidity_percent"),
            rain=rain,
            cloud=frame.area("cloud_percent"),
            sunshine=sunshine,
            sunnier_than_week=sunnier,
            sensor_temperature=known(frame.temperature),
            sensor_offset=sensor_offset,
        )
        by_hour += [warmer, sunnier / 100, sensor_offset, np.log1p(np.maximum(rain, 0))]
    return Features(
        names=list(columns),
        numbers=np.column_stack(list(columns.values())),
        by_hour=np.column_stack(by_hour),
        hour_of_day=frame.hour_of_day,
        weekday=frame.weekday,
        anchor=anchor,
    )
