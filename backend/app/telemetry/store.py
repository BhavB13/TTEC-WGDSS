"""Database access for telemetry. Raw rows are append-only; the rest is derived."""

from __future__ import annotations

import json
from datetime import datetime, timedelta

from sqlalchemy import exists, func, select

from app.core.config import Settings, settings
from app.database.session import SessionLocal
from app.models.telemetry import (
    TelemetryClean,
    TelemetryCollectorState,
    TelemetryHourly,
    TelemetryRaw,
)
from app.telemetry.cleaning import JUMP_MEMORY, CleanPoint, RawPoint, clean_series, hourly_mean
from app.telemetry.client import RawReading
from app.telemetry.clock import hour_floor, hours_between
from app.telemetry.fields import cleaning_rules

LIVE_SOURCE = "scada_api"
SIMULATOR_SOURCE = "simulator"
COLLECTED_SOURCES = (LIVE_SOURCE, SIMULATOR_SOURCE)


class TelemetryStore:
    def __init__(self, session_factory=SessionLocal, config: Settings = settings) -> None:
        self.session_factory = session_factory
        self.config = config
        self.rules = cleaning_rules()
        self.good_quality = _names(config.SCADA_API_GOOD_QUALITY)
        self.bad_quality = _names(config.SCADA_API_BAD_QUALITY)

    # -- writing -----------------------------------------------------------

    def add_raw(
        self,
        readings: list[RawReading],
        fields_by_tag: dict[str, str],
        received_at: datetime,
        source: str = LIVE_SOURCE,
    ) -> dict[str, list[datetime]]:
        """Store new or revised readings.

        Returns the times still waiting to be judged in the period the readings
        cover. That includes any left behind by an interrupted run.
        """

        wanted = [item for item in readings if item.tag in fields_by_tag]
        if not wanted:
            return {}
        times = [item.observed_at for item in wanted]
        period = TelemetryRaw.observed_at.between(min(times), max(times))
        with self.session_factory.begin() as session:
            latest: dict[tuple[str, datetime], tuple[str, str, str]] = {}
            for row in session.execute(
                select(
                    TelemetryRaw.tag,
                    TelemetryRaw.observed_at,
                    TelemetryRaw.raw_value,
                    TelemetryRaw.raw_quality,
                    TelemetryRaw.unit,
                )
                .where(
                    TelemetryRaw.source == source,
                    TelemetryRaw.tag.in_({item.tag for item in wanted}),
                    period,
                )
                .order_by(TelemetryRaw.id)
            ):
                latest[row[0], row[1]] = tuple(row[2:])
            versions: dict[tuple[str, datetime], list[RawReading]] = {}
            for item in wanted:
                versions.setdefault((item.tag, item.observed_at), []).append(item)
            for key, items in versions.items():
                current = latest.get(key)
                if _content(items[-1]) == current:
                    continue
                for item in items:
                    if _content(item) == current:
                        continue
                    current = _content(item)
                    session.add(
                        TelemetryRaw(
                            field=fields_by_tag[item.tag],
                            tag=item.tag,
                            observed_at=item.observed_at,
                            received_at=received_at,
                            value=item.value,
                            raw_value=item.raw_value,
                            raw_quality=item.raw_quality,
                            unit=item.unit,
                            source=source,
                        )
                    )
            session.flush()
            judged = exists().where(
                TelemetryClean.field == TelemetryRaw.field,
                TelemetryClean.observed_at == TelemetryRaw.observed_at,
                TelemetryClean.raw_id >= TelemetryRaw.id,
            )
            waiting: dict[str, list[datetime]] = {}
            for name, moment in session.execute(
                select(TelemetryRaw.field, TelemetryRaw.observed_at)
                .distinct()
                .where(
                    period,
                    TelemetryRaw.field.in_({fields_by_tag[item.tag] for item in wanted}),
                    ~judged,
                )
            ):
                waiting.setdefault(name, []).append(moment)
        return waiting

    def collected_source(self) -> str | None:
        """Where the collected readings in this database come from."""

        with self.session_factory() as session:
            return session.scalar(select(TelemetryRaw.source).limit(1))

    def last_observed(self, name: str) -> datetime | None:
        with self.session_factory() as session:
            return session.scalar(
                select(func.max(TelemetryRaw.observed_at)).where(TelemetryRaw.field == name)
            )

    def rebuild(self, name: str, start: datetime, end: datetime, now: datetime) -> None:
        """Re-judge readings in ``[start, end]`` and the hours they touch."""

        rule = self.rules[name]
        # A new reading can settle an earlier jump or complete a frozen run.
        memory = max(JUMP_MEMORY, timedelta(minutes=rule.stuck_minutes or 0))
        first, last = start - memory, end + memory
        with self.session_factory.begin() as session:
            rows = session.execute(
                select(
                    TelemetryRaw.id,
                    TelemetryRaw.observed_at,
                    TelemetryRaw.received_at,
                    TelemetryRaw.value,
                    TelemetryRaw.raw_quality,
                    TelemetryRaw.unit,
                    TelemetryRaw.source,
                )
                .where(
                    TelemetryRaw.field == name,
                    TelemetryRaw.observed_at.between(first - 2 * memory, last + memory),
                )
                .order_by(TelemetryRaw.id)
            ).all()
            cleaned = [
                item
                for item in clean_series([self._point(row) for row in rows], rule)
                if first <= item.observed_at <= last
            ]
            self._save_clean(session, name, first, last, cleaned)
            session.flush()
            if rows:
                self._rebuild_hours(session, name, first, last, now, rows[-1].source)

    @staticmethod
    def _save_clean(session, name, first, last, cleaned) -> None:
        """Write only the judgements that changed."""

        existing = {
            row.observed_at: row
            for row in session.scalars(
                select(TelemetryClean).where(
                    TelemetryClean.field == name,
                    TelemetryClean.observed_at.between(first, last),
                )
            )
        }
        for item in cleaned:
            row = existing.get(item.observed_at)
            if row is None:
                row = TelemetryClean(field=name, observed_at=item.observed_at)
                session.add(row)
            row.known_at = item.known_at
            row.value = item.value
            row.status = item.status
            row.flags = json.dumps(item.flags)
            row.raw_id = item.raw_id

    def _rebuild_hours(self, session, name, first, last, now, source) -> None:
        max_gap = timedelta(minutes=self.config.TELEMETRY_MAX_GAP_MINUTES)
        normal_gap = timedelta(seconds=2 * self.config.SCADA_API_POLL_SECONDS)
        rows = session.execute(
            select(
                TelemetryClean.observed_at,
                TelemetryClean.known_at,
                TelemetryClean.value,
                TelemetryClean.status,
            )
            .where(
                TelemetryClean.field == name,
                TelemetryClean.observed_at.between(
                    hour_floor(first) - max_gap, hour_floor(last) + timedelta(hours=1) + max_gap
                ),
            )
            .order_by(TelemetryClean.observed_at)
        ).all()
        points = [
            CleanPoint(row.observed_at, row.known_at, row.value, row.status) for row in rows
        ]
        hours = {
            row.hour_start: row
            for row in session.scalars(
                select(TelemetryHourly).where(
                    TelemetryHourly.field == name,
                    TelemetryHourly.hour_start.between(hour_floor(first), last),
                )
            )
        }
        for hour in hours_between(first, last + timedelta(microseconds=1)):
            if hour + timedelta(hours=1) > now:
                break
            mean = hourly_mean(
                points,
                hour,
                max_gap=max_gap,
                normal_gap=normal_gap,
                minimum_coverage=self.config.SCADA_MIN_HOURLY_COVERAGE,
            )
            existing = hours.get(hour)
            if existing is not None and existing.source not in COLLECTED_SOURCES and mean.value is None:
                continue  # a partial live hour must not erase a complete imported one
            if existing is None:
                if mean.sample_count == 0 and mean.coverage == 0:
                    continue
                existing = TelemetryHourly(field=name, hour_start=hour)
                session.add(existing)
            existing.value = mean.value
            existing.coverage = mean.coverage
            existing.filled_minutes = mean.filled_minutes
            existing.sample_count = mean.sample_count
            existing.status = mean.status
            existing.source = source
            existing.available_at = mean.available_at

    def _point(self, row) -> RawPoint:
        text = row.raw_quality.strip().lower()
        quality = (
            "good"
            if text in self.good_quality
            else "bad" if text in self.bad_quality else "uncertain"
        )
        return RawPoint(row.observed_at, row.received_at, row.value, quality, row.id, row.unit)

    def import_hours(
        self,
        name: str,
        values: dict[datetime, float],
        source: str,
        available_delay: timedelta = timedelta(hours=1),
    ) -> int:
        """Load historical hourly means. Live hours are never replaced."""

        rule = self.rules[name]
        written = 0
        with self.session_factory.begin() as session:
            existing = {
                row.hour_start: row
                for row in session.scalars(
                    select(TelemetryHourly).where(TelemetryHourly.field == name)
                )
            }
            for hour, value in values.items():
                if hour != hour_floor(hour) or not rule.minimum <= value <= rule.maximum:
                    continue
                row = existing.get(hour)
                if row is not None and row.source in COLLECTED_SOURCES and row.value is not None:
                    continue
                if row is None:
                    row = TelemetryHourly(field=name, hour_start=hour)
                    session.add(row)
                row.value, row.coverage, row.filled_minutes = float(value), 1.0, 0.0
                row.sample_count, row.status, row.source = 0, "UNCERTAIN", source
                row.available_at = hour + timedelta(hours=1) + available_delay
                written += 1
        return written

    # -- reading -----------------------------------------------------------

    def latest(self, name: str, now: datetime) -> tuple[TelemetryClean | None, TelemetryClean | None]:
        """Return ``(newest usable reading, newest reading of any status)``."""

        base = (
            select(TelemetryClean)
            .where(TelemetryClean.field == name, TelemetryClean.observed_at <= now)
            .order_by(TelemetryClean.observed_at.desc())
            .limit(1)
        )
        with self.session_factory() as session:
            newest = session.scalar(base)
            usable = session.scalar(
                base.where(TelemetryClean.status.in_(("GOOD", "UNCERTAIN")))
            )
        return usable, newest

    def readings(self, name: str, start: datetime, end: datetime) -> list[TelemetryClean]:
        with self.session_factory() as session:
            return list(
                session.scalars(
                    select(TelemetryClean)
                    .where(
                        TelemetryClean.field == name,
                        TelemetryClean.observed_at.between(start, end),
                    )
                    .order_by(TelemetryClean.observed_at)
                )
            )

    def hourly(self, name: str, start: datetime, end: datetime) -> list[TelemetryHourly]:
        with self.session_factory() as session:
            return list(
                session.scalars(
                    select(TelemetryHourly)
                    .where(
                        TelemetryHourly.field == name,
                        TelemetryHourly.hour_start >= start,
                        TelemetryHourly.hour_start < end,
                    )
                    .order_by(TelemetryHourly.hour_start)
                )
            )

    def missing_hours(self, name: str, start: datetime, end: datetime) -> list[datetime]:
        complete = {row.hour_start for row in self.hourly(name, start, end) if row.value is not None}
        return [
            hour
            for hour in hours_between(start, end)
            if hour >= start and hour + timedelta(hours=1) <= end and hour not in complete
        ]

    def counts(self) -> dict[str, dict[str, int]]:
        with self.session_factory() as session:
            rows = session.execute(
                select(TelemetryClean.field, TelemetryClean.status, func.count()).group_by(
                    TelemetryClean.field, TelemetryClean.status
                )
            )
            result: dict[str, dict[str, int]] = {}
            for name, status, count in rows:
                result.setdefault(name, {})[status] = count
        return result

    # -- collector progress ------------------------------------------------

    def progress(self) -> dict[str, TelemetryCollectorState]:
        with self.session_factory() as session:
            return {row.field: row for row in session.scalars(select(TelemetryCollectorState))}

    def save_progress(
        self, name: str, searched_through: datetime, rescanned_at: datetime | None = None
    ) -> None:
        with self.session_factory.begin() as session:
            row = session.get(TelemetryCollectorState, name)
            if row is None:
                row = TelemetryCollectorState(field=name)
                session.add(row)
            if row.searched_through is None or searched_through > row.searched_through:
                row.searched_through = searched_through
            if rescanned_at is not None:
                row.last_rescan_at = rescanned_at


def _content(item: RawReading) -> tuple[str, str, str]:
    return item.raw_value, item.raw_quality, item.unit


def _names(text: str) -> set[str]:
    return {item.strip().lower() for item in text.split(",") if item.strip()}
