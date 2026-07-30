from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import select

from app.models.scada import ScadaGridSnapshot
from app.services.data_period_policy import DataPeriodPolicy


ACCEPTED_REPLAY_QUALITY = frozenset({"GOOD", "USABLE_WITH_WARNING"})


@dataclass(frozen=True)
class ScadaReplayAvailability:
    source_start_at: datetime | None
    source_end_at: datetime | None
    available_dates: tuple[date, ...]
    complete_dates: tuple[date, ...]
    partial_dates: tuple[date, ...]


class ScadaReplayAvailabilityService:
    """Resolve the archive window that has usable five-tag SCADA evidence."""

    def __init__(self, policy: DataPeriodPolicy | None = None) -> None:
        self.policy = policy or DataPeriodPolicy.from_settings()

    def summarize(self, session) -> ScadaReplayAvailability:
        snapshots = list(
            session.scalars(
                select(ScadaGridSnapshot)
                .where(
                    ScadaGridSnapshot.timestamp
                    >= self.policy.replay_archive_start_at,
                    ScadaGridSnapshot.timestamp
                    < self.policy.replay_archive_end_exclusive,
                )
                .order_by(ScadaGridSnapshot.timestamp)
            )
        )
        usable = [
            snapshot
            for snapshot in snapshots
            if is_replay_usable_snapshot(snapshot)
        ]
        if not usable:
            return ScadaReplayAvailability(
                source_start_at=None,
                source_end_at=None,
                available_dates=(),
                complete_dates=(),
                partial_dates=(),
            )

        usable_hours: dict[date, set[int]] = {}
        for snapshot in usable:
            usable_hours.setdefault(snapshot.timestamp.date(), set()).add(
                snapshot.timestamp.hour
            )

        available_dates = tuple(sorted(usable_hours))
        complete_dates = tuple(
            day
            for day in available_dates
            if usable_hours[day] == set(range(24))
        )
        complete_set = set(complete_dates)
        return ScadaReplayAvailability(
            source_start_at=usable[0].timestamp,
            source_end_at=usable[-1].timestamp,
            available_dates=available_dates,
            complete_dates=complete_dates,
            partial_dates=tuple(
                day for day in available_dates if day not in complete_set
            ),
        )


def is_replay_usable_snapshot(snapshot: ScadaGridSnapshot) -> bool:
    return (
        snapshot.quality_status in ACCEPTED_REPLAY_QUALITY
        and not snapshot.missing_fields.strip()
        and all(
            value is not None
            for value in (
                snapshot.current_demand_mw,
                snapshot.temperature_c,
                snapshot.spinning_reserve_mw,
                snapshot.available_capacity_mw,
                snapshot.online_capacity_mw,
            )
        )
    )
