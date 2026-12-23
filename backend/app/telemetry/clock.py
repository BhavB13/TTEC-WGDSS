"""Telemetry times are stored as naive UTC and shown in Trinidad time."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

TRINIDAD_TZ = ZoneInfo("America/Port_of_Spain")


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def to_utc_naive(value: datetime, assume: ZoneInfo | timezone = timezone.utc) -> datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=assume)
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def to_local(value: datetime) -> datetime:
    """Naive UTC to timezone-aware Trinidad time."""

    return value.replace(tzinfo=timezone.utc).astimezone(TRINIDAD_TZ)


def hour_floor(value: datetime) -> datetime:
    return value.replace(minute=0, second=0, microsecond=0)


def hours_between(start: datetime, end: datetime):
    hour = hour_floor(start)
    while hour < end:
        yield hour
        hour += timedelta(hours=1)
