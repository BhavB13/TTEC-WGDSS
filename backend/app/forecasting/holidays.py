"""Trinidad and Tobago public holidays."""

from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache

from app.core.config import settings

# Eid-ul-Fitr and Divali follow the moon and are proclaimed each year. Confirm
# future years and add them with FORECAST_EXTRA_HOLIDAY_DATES.
PROCLAIMED = (date(2025, 3, 31), date(2025, 10, 20), date(2026, 3, 20), date(2026, 11, 8))


@lru_cache(maxsize=64)
def holidays(year: int, extra: str | None = None) -> frozenset[date]:
    easter = _easter(year)
    fixed = [
        date(year, 1, 1),
        date(year, 3, 30),  # Spiritual Baptist Liberation Day
        date(year, 5, 30),  # Indian Arrival Day
        date(year, 6, 19),  # Labour Day
        date(year, 8, 1),  # Emancipation Day
        date(year, 8, 31),  # Independence Day
        date(year, 9, 24),  # Republic Day
        date(year, 12, 25),
        date(year, 12, 26),
        *(day for day in PROCLAIMED if day.year == year),
    ]
    # A holiday on a Sunday is also observed on the Monday.
    days = {*fixed, *(day + timedelta(days=1) for day in fixed if day.weekday() == 6)}
    # Carnival Monday and Tuesday are not legal holidays but load behaves like one.
    days.update(easter + timedelta(days=offset) for offset in (-48, -47, -2, 1, 60))
    for text in (settings.FORECAST_EXTRA_HOLIDAY_DATES if extra is None else extra).split(","):
        if text.strip():
            day = date.fromisoformat(text.strip())
            if day.year == year:
                days.add(day)
    return frozenset(days)


def is_holiday(day: date) -> bool:
    return day in holidays(day.year)


def _easter(year: int) -> date:
    a, b, c = year % 19, year // 100, year % 100
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    month, day = divmod(h + m - 7 * n + 114, 31)
    return date(year, month, day + 1)
