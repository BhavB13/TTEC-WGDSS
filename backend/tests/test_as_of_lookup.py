"""The availability gate must be structural, not conventional.

Two leakage defects of the same shape were found in review, the second in code
written after the first was fixed. These tests pin the properties that make the
gate impossible to bypass by accident rather than merely easy to remember.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

import pytest

from app.services.as_of_lookup import AsOfLookup


@dataclass(frozen=True)
class _Row:
    observed: datetime
    available: datetime
    value: float


def _rows() -> list[_Row]:
    base = datetime(2026, 6, 20)
    return [
        _Row(base + timedelta(hours=h), base + timedelta(hours=h, minutes=55), 800 + h)
        for h in range(6)
    ]


def _lookup(rows, cutoff):
    return AsOfLookup.at(
        rows,
        cutoff=cutoff,
        observed_at=lambda r: r.observed,
        available_at=lambda r: r.available,
    )


def test_entry_available_after_cutoff_is_withheld():
    rows = _rows()
    late = _Row(datetime(2026, 6, 20, 3), datetime(2026, 6, 20, 9), 999.0)
    rows[3] = late

    lookup = _lookup(rows, datetime(2026, 6, 20, 5))

    assert lookup.value_at(datetime(2026, 6, 20, 3)) is None
    assert lookup.value_at(datetime(2026, 6, 20, 2)).value == 802
    # Hour 3 was backfilled late, and hour 5 does not finalize until 05:55,
    # which is itself after the 05:00 cutoff.
    assert lookup.withheld == 2


def test_a_plain_dict_cannot_stand_in_for_the_lookup():
    """`value_at` is deliberately not `get`.

    If the feature helpers accepted anything dict-shaped, an ungated map would
    substitute silently. It must fail loudly instead.
    """
    plain = {row.observed: row for row in _rows()}

    assert not hasattr(plain, "value_at")
    with pytest.raises(AttributeError):
        plain.value_at(datetime(2026, 6, 20, 1))  # type: ignore[attr-defined]


def test_reading_before_a_cutoff_is_set_is_refused():
    lookup = AsOfLookup.rolling(
        _rows(),
        observed_at=lambda r: r.observed,
        available_at=lambda r: r.available,
    )

    with pytest.raises(ValueError, match="no cutoff"):
        lookup.value_at(datetime(2026, 6, 20, 1))


def test_cutoff_cannot_move_backwards():
    lookup = AsOfLookup.rolling(
        _rows(),
        observed_at=lambda r: r.observed,
        available_at=lambda r: r.available,
    )
    lookup.advance_to(datetime(2026, 6, 20, 4))

    with pytest.raises(ValueError, match="cannot move backwards"):
        lookup.advance_to(datetime(2026, 6, 20, 2))


def test_rolling_admission_matches_filter_then_rebuild():
    """The incremental build must not diverge from the obvious construction."""
    rows = _rows()
    rows[2] = _Row(datetime(2026, 6, 20, 2), datetime(2026, 6, 20, 8), 111.0)

    rolling = AsOfLookup.rolling(
        rows,
        observed_at=lambda r: r.observed,
        available_at=lambda r: r.available,
    )

    for hour in range(6):
        cutoff = datetime(2026, 6, 20, hour)
        rolling.advance_to(cutoff)
        expected = _lookup(rows, cutoff)
        for probe in range(6):
            at = datetime(2026, 6, 20, probe)
            assert rolling.value_at(at) == expected.value_at(at)


def test_latest_observation_wins_within_one_bucket():
    """Two rows can share a bucket key; the later observation must win."""
    bucket = datetime(2026, 6, 20, 1)
    early = _Row(bucket, datetime(2026, 6, 20, 1, 10), 10.0)
    later = _Row(bucket, datetime(2026, 6, 20, 1, 50), 20.0)

    lookup = AsOfLookup.at(
        [later, early],
        cutoff=datetime(2026, 6, 20, 3),
        observed_at=lambda r: r.observed,
        available_at=lambda r: r.available,
        order_at=lambda r: r.available,
    )

    assert lookup.value_at(bucket).value == 20.0
