"""The storage and bucketing time contract for WGDSS.

Every datetime the application reasons about is Trinidad civil time. Trinidad
and Tobago observes UTC-04:00 year round and does not apply daylight saving, so
a naive Trinidad-local datetime is unambiguous.

The contract is:

    Any datetime read back from the database is normalised to naive Trinidad
    local time before it is truncated, bucketed, or compared.

This matters because the datetime columns are declared ``DateTime(timezone=True)``.
SQLite does not preserve ``tzinfo``, so it returns the stored field values
unchanged and the contract holds for free. PostgreSQL stores ``timestamptz``
and returns the instant re-expressed in the session timezone, normally UTC.
Code that truncates such a value without converting first keeps the UTC hour
and silently shifts every hour-of-day by four.

`local_naive` converts. `hour_floor` and `hour_ceil` convert and then truncate,
so a caller cannot truncate an unconverted value by accident.

Note that ``value.replace(tzinfo=None)`` is *not* a conversion. It discards the
offset and keeps the wall-clock fields, which is exactly the shift this module
exists to prevent.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

TRINIDAD_TZ = ZoneInfo("America/Port_of_Spain")

_HOUR = timedelta(hours=1)


def local_naive(value: datetime) -> datetime:
    """Return ``value`` as naive Trinidad local time.

    A naive input is assumed to already be Trinidad local, which is what every
    ingestion path produces. An aware input is converted, never stripped.
    """
    if value.tzinfo is None:
        return value
    return value.astimezone(TRINIDAD_TZ).replace(tzinfo=None)


def hour_floor(value: datetime) -> datetime:
    """Normalise to Trinidad local time, then truncate to the hour."""
    return local_naive(value).replace(minute=0, second=0, microsecond=0)


def hour_ceil(value: datetime) -> datetime:
    """Normalise to Trinidad local time, then round forward to the hour."""
    local = local_naive(value)
    floored = local.replace(minute=0, second=0, microsecond=0)
    return floored if local == floored else floored + _HOUR
