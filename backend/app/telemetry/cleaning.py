"""Decide which readings can be trusted, and build hourly means from them.

Pure functions: no database, clock or settings access.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.telemetry.fields import CleaningRule

GOOD = "GOOD"
UNCERTAIN = "UNCERTAIN"  # usable, but the source did not vouch for it
SUSPECT = "SUSPECT"  # waiting for the next reading to confirm a jump
REJECTED = "REJECTED"
USABLE = (GOOD, UNCERTAIN)

# Beyond this silence the previous reading says little about the next one.
JUMP_MEMORY = timedelta(minutes=30)
FUTURE_TOLERANCE = timedelta(minutes=2)


@dataclass(frozen=True)
class RawPoint:
    observed_at: datetime
    received_at: datetime
    value: float | None
    quality: str  # "good", "uncertain" or "bad"
    raw_id: int = 0
    unit: str | None = None  # None skips the unit check


@dataclass
class CleanPoint:
    observed_at: datetime
    known_at: datetime
    value: float | None
    status: str
    raw_id: int = 0
    flags: list[str] = field(default_factory=list)

    @property
    def usable(self) -> bool:
        return self.status in USABLE and self.value is not None


# Multipliers and offsets into WGDSS units.
_UNITS = {
    "MW": {"mw": (1, 0), "megawatt": (1, 0), "megawatts": (1, 0), "kw": (0.001, 0), "gw": (1000, 0)},
    "C": {
        "c": (1, 0), "degc": (1, 0), "deg c": (1, 0), "\u00b0c": (1, 0), "celsius": (1, 0),
        "f": (5 / 9, -160 / 9), "degf": (5 / 9, -160 / 9), "deg f": (5 / 9, -160 / 9),
        "\u00b0f": (5 / 9, -160 / 9),
    },
}


def clean_series(points: list[RawPoint], rule: CleaningRule) -> list[CleanPoint]:
    """Judge one field's readings. The newest version of a repeated time wins."""

    latest: dict[datetime, RawPoint] = {}
    for point in sorted(points, key=lambda item: item.raw_id):
        latest[point.observed_at] = point
    result = [_basic_checks(latest[key], rule) for key in sorted(latest)]
    _check_jumps([item for item in result if item.usable], rule)
    if rule.stuck_minutes is not None:
        _check_stuck(
            [item for item in result if item.usable],
            timedelta(minutes=rule.stuck_minutes),
        )
    return result


def _basic_checks(point: RawPoint, rule: CleaningRule) -> CleanPoint:
    clean = CleanPoint(
        observed_at=point.observed_at,
        known_at=point.received_at,
        value=point.value,
        status=GOOD if point.quality == "good" else UNCERTAIN,
        raw_id=point.raw_id,
    )
    if point.quality == "uncertain":
        clean.flags.append("source_quality_uncertain")
    problem = None
    unit = (point.unit or "").strip().lower()
    if point.unit is not None and not unit:
        clean.flags.append("unit_not_supplied")
    if unit and clean.value is not None:
        scale, offset = _UNITS[rule.unit].get(unit, (None, 0))
        if scale is None:
            problem = "unit_not_recognised"
        elif (scale, offset) != (1, 0):
            clean.value = clean.value * scale + offset
            clean.flags.append("unit_converted")
    if problem:
        pass
    elif clean.value is None:
        problem = "no_value"
    elif point.quality == "bad":
        problem = "source_quality_bad"
    elif not rule.minimum <= clean.value <= rule.maximum:
        problem = "out_of_range"
    elif point.observed_at > point.received_at + FUTURE_TOLERANCE:
        problem = "timestamp_in_future"
    if problem:
        clean.status = REJECTED
        clean.flags.append(problem)
    return clean


def _check_jumps(points: list[CleanPoint], rule: CleaningRule) -> None:
    def far(a: CleanPoint, b: CleanPoint) -> bool:
        minutes = abs((b.observed_at - a.observed_at).total_seconds()) / 60
        return abs(b.value - a.value) > rule.max_step + rule.max_rate_per_minute * minutes

    previous: CleanPoint | None = None
    for index, point in enumerate(points):
        if (
            previous is None
            or point.observed_at - previous.observed_at > JUMP_MEMORY
            or not far(previous, point)
        ):
            previous = point
            continue
        following = points[index + 1] if index + 1 < len(points) else None
        if following is None or following.observed_at - point.observed_at > JUMP_MEMORY:
            # Nothing can confirm it yet. Judged again when more data arrives.
            point.status = SUSPECT
            point.flags.append("unconfirmed_jump")
            continue
        point.known_at = max(point.known_at, following.known_at)
        continues = (following.value - point.value) * (point.value - previous.value) > 0
        if not far(point, following) or (continues and far(previous, following)):
            # A trip or load loss is real news, so a sustained change is kept.
            point.flags.append("level_shift")
            previous = point
        else:
            point.status = REJECTED
            point.flags.append("isolated_spike")


def _check_stuck(points: list[CleanPoint], limit: timedelta) -> None:
    start = 0
    for index in range(1, len(points) + 1):
        if (
            index < len(points)
            and points[index].value == points[start].value
            # Silence in between proves nothing about the sensor.
            and points[index].observed_at - points[index - 1].observed_at <= JUMP_MEMORY
        ):
            continue
        run = points[start:index]
        if run[-1].observed_at - run[0].observed_at >= limit:
            # The first reading was genuine; everything after it is a repeat.
            proven_at = next(
                item.known_at for item in run if item.observed_at - run[0].observed_at >= limit
            )
            for point in run[1:]:
                point.known_at = max(point.known_at, proven_at)
                point.status = REJECTED
                point.flags.append("stuck")
        start = index


@dataclass(frozen=True)
class HourlyMean:
    hour_start: datetime
    value: float | None
    coverage: float
    filled_minutes: float
    sample_count: int
    status: str
    available_at: datetime


def hourly_mean(
    points: list[CleanPoint],
    hour_start: datetime,
    *,
    max_gap: timedelta,
    normal_gap: timedelta,
    minimum_coverage: float,
) -> HourlyMean:
    """Time-weighted mean over one hour.

    Straight lines join readings up to ``max_gap`` apart. Longer gaps stay
    empty and count against coverage, so no long outage is ever invented over.
    """

    hour_end = hour_start + timedelta(hours=1)
    usable = [item for item in points if item.usable]
    covered = area = filled = 0.0
    used: list[CleanPoint] = []
    for left, right in zip(usable, usable[1:]):
        gap = right.observed_at - left.observed_at
        begin, end = max(left.observed_at, hour_start), min(right.observed_at, hour_end)
        if gap > max_gap or end <= begin:
            continue
        slope = (right.value - left.value) / gap.total_seconds()
        first = left.value + slope * (begin - left.observed_at).total_seconds()
        last = left.value + slope * (end - left.observed_at).total_seconds()
        seconds = (end - begin).total_seconds()
        area += (first + last) / 2 * seconds
        covered += seconds
        if gap > normal_gap:
            filled += seconds
        used.extend((left, right))
    coverage = covered / 3600
    complete = coverage >= minimum_coverage
    # Rejections shape the mean too, so their timing counts as well.
    known = [
        item.known_at
        for item in points
        if used and used[0].observed_at <= item.observed_at <= used[-1].observed_at
    ]
    uncertain = any(item.status == UNCERTAIN for item in used)
    return HourlyMean(
        hour_start=hour_start,
        value=round(area / covered, 4) if complete else None,
        coverage=round(coverage, 4),
        filled_minutes=round(filled / 60, 2),
        sample_count=sum(hour_start <= item.observed_at < hour_end for item in usable),
        status="INCOMPLETE" if not complete else (UNCERTAIN if uncertain else GOOD),
        available_at=max([hour_end, *known]),
    )
