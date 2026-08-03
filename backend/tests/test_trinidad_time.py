"""Hour bucketing must normalise before it truncates.

The datetime columns are declared `DateTime(timezone=True)`. SQLite does not
preserve tzinfo and returns the stored fields unchanged, so a helper that
truncates without converting looks correct in these tests' usual environment.
PostgreSQL returns the instant re-expressed in the session timezone, normally
UTC, and the same helper would then keep the UTC hour and shift every bucket by
the Trinidad offset.

These tests feed aware UTC values directly, which is what a PostgreSQL read
looks like, so the regression is caught without needing PostgreSQL.
"""

from __future__ import annotations

from datetime import datetime, timezone

from app.services.scada_alignment_service import _ceil_hour, _hour_key
from app.services.scada_snapshot_service import _hour_bucket
from app.services.trinidad_time import hour_ceil, hour_floor, local_naive

# Trinidad is UTC-04:00 year round, so 22:30Z is 18:30 local the same day.
AWARE_UTC = datetime(2026, 6, 20, 22, 30, tzinfo=timezone.utc)
LOCAL_EQUIVALENT = datetime(2026, 6, 20, 18, 30)


def test_local_naive_converts_rather_than_stripping():
    assert local_naive(AWARE_UTC) == LOCAL_EQUIVALENT
    # `replace(tzinfo=None)` is the bug this guards against.
    assert AWARE_UTC.replace(tzinfo=None) != LOCAL_EQUIVALENT


def test_naive_input_is_treated_as_already_local():
    assert local_naive(LOCAL_EQUIVALENT) == LOCAL_EQUIVALENT


def test_hour_floor_and_ceil_use_local_time():
    assert hour_floor(AWARE_UTC) == datetime(2026, 6, 20, 18)
    assert hour_ceil(AWARE_UTC) == datetime(2026, 6, 20, 19)


def test_hour_ceil_leaves_an_exact_hour_alone():
    exact = datetime(2026, 6, 20, 18)
    assert hour_ceil(exact) == exact


def test_snapshot_bucketing_does_not_shift_on_aware_input():
    """`ScadaSnapshotService` hour buckets, as a PostgreSQL read would supply."""
    assert _hour_bucket(AWARE_UTC) == datetime(2026, 6, 20, 18)
    assert _hour_bucket(LOCAL_EQUIVALENT) == datetime(2026, 6, 20, 18)


def test_alignment_bucketing_does_not_shift_on_aware_input():
    assert _hour_key(AWARE_UTC) == datetime(2026, 6, 20, 18)
    assert _ceil_hour(AWARE_UTC) == datetime(2026, 6, 20, 19)
    assert _hour_key(LOCAL_EQUIVALENT) == datetime(2026, 6, 20, 18)


def test_aware_and_naive_forms_of_one_instant_bucket_identically():
    """The same instant must land in the same bucket from either backend."""
    assert _hour_bucket(AWARE_UTC) == _hour_bucket(LOCAL_EQUIVALENT)
    assert _hour_key(AWARE_UTC) == _hour_key(LOCAL_EQUIVALENT)
