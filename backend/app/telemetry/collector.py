"""Background SCADA collection with retry, resume and gap recovery."""

from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.core.config import Settings, settings
from app.telemetry.client import ScadaApiClient, ScadaApiError, TelemetrySource
from app.telemetry.clock import hour_floor, utc_now
from app.telemetry.fields import FIELDS, tag_map
from app.telemetry.store import LIVE_SOURCE, SIMULATOR_SOURCE, TelemetryStore

logger = logging.getLogger(__name__)

MAX_BACKOFF_SECONDS = 300
# A feed this far behind is still re-read from its last reading on every poll.
TAIL_LIMIT = timedelta(hours=2)


@dataclass
class CollectorHealth:
    enabled: bool = False
    running: bool = False
    last_attempt_at: datetime | None = None
    last_success_at: datetime | None = None
    consecutive_failures: int = 0
    last_error: str | None = None
    malformed_records: int = 0
    unknown_tags: int = 0


@dataclass(frozen=True)
class CycleResult:
    ok: bool
    added: dict[str, int] = field(default_factory=dict)


class TelemetryCollector:
    def __init__(
        self,
        source: TelemetrySource | None = None,
        store: TelemetryStore | None = None,
        config: Settings = settings,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.config = config
        self.store = store or TelemetryStore(config=config)
        self.clock = clock
        self.tags = tag_map()
        self.fields_by_tag = {tag: name for name, tag in self.tags.items()}
        self.source = source or ScadaApiClient(config)
        self.health = CollectorHealth(enabled=True)
        self._lock = threading.Lock()

    def collect_once(self) -> CycleResult:
        """Read everything new since last time. Never raises on a source failure."""

        with self._lock:
            now = self.clock()
            self.health.last_attempt_at = now
            added: dict[str, int] = {}
            try:
                for (start, rescan), names in self._windows(now).items():
                    self._collect_window(names, start, now, rescan, added)
            except ScadaApiError as exc:
                return self._failed(str(exc), added)
            except Exception as exc:  # keep collecting whatever happens
                logger.exception("Telemetry cycle failed")
                return self._failed(f"Internal error ({type(exc).__name__})", added)
            self.health.last_success_at = now
            self.health.consecutive_failures = 0
            self.health.last_error = None
            return CycleResult(True, added)

    def _failed(self, message: str, added: dict[str, int]) -> CycleResult:
        self.health.consecutive_failures += 1
        self.health.last_error = message
        logger.warning("SCADA read failed: %s", message)
        return CycleResult(False, added)

    def _windows(self, now: datetime) -> dict[tuple[datetime, bool], list[str]]:
        """Group fields that need the same period, to keep requests few."""

        oldest = now - timedelta(hours=self.config.SCADA_API_MAX_BACKFILL_HOURS)
        overlap = timedelta(seconds=self.config.SCADA_API_OVERLAP_SECONDS)
        rescan_every = timedelta(minutes=self.config.SCADA_API_RESCAN_MINUTES)
        progress = self.store.progress()
        windows: dict[tuple[datetime, bool], list[str]] = {}
        for name in FIELDS:
            state = progress.get(name)
            if state is None or state.searched_through is None:
                key = (oldest, True)
            else:
                start = state.searched_through
                # Asking is not receiving: a late feed still owes this period.
                last = self.store.last_observed(name)
                if last is not None and now - last <= TAIL_LIMIT:
                    start = min(start, last)
                start -= overlap
                rescan = state.last_rescan_at is None or now - state.last_rescan_at >= rescan_every
                if rescan:
                    # The last day is enough: older holes were already asked for
                    # many times, and imports can still fill them.
                    day = max(oldest, hour_floor(now) - timedelta(hours=24))
                    missing = self.store.missing_hours(name, day, hour_floor(now))
                    if missing:
                        start = min(start, missing[0])
                key = (max(start, oldest), rescan)
            windows.setdefault(key, []).append(name)
        return windows

    def _collect_window(self, names, start, now, rescan, added) -> None:
        step = timedelta(hours=self.config.SCADA_API_CHUNK_HOURS)
        while start < now:
            end = min(start + step, now)
            batch = self.source.fetch([self.tags[name] for name in names], start, end)
            self.health.malformed_records += batch.malformed
            self.health.unknown_tags += sum(
                item.tag not in self.fields_by_tag for item in batch.readings
            )
            source = SIMULATOR_SOURCE if batch.simulated else LIVE_SOURCE
            existing = self.store.collected_source()
            if batch.readings and existing not in (None, source):
                raise ScadaApiError(
                    "This database already holds "
                    + ("simulated" if existing == SIMULATOR_SOURCE else "real SCADA")
                    + " readings. Use a separate database"
                )
            new = self.store.add_raw(batch.readings, self.fields_by_tag, now, source)
            for name, times in new.items():
                self.store.rebuild(name, min(times), max(times), now)
                added[name] = added.get(name, 0) + len(times)
            for name in names:
                # Close hours that ended without a new reading in this chunk.
                if name not in new:
                    self.store.rebuild(name, end - timedelta(hours=1), end, now)
                self.store.save_progress(name, end)
            start = end
        if rescan:
            for name in names:
                self.store.save_progress(name, now, rescanned_at=now)

    def delay_seconds(self) -> float:
        failures = self.health.consecutive_failures
        if failures == 0:
            return self.config.SCADA_API_POLL_SECONDS
        return min(MAX_BACKOFF_SECONDS, self.config.SCADA_API_POLL_SECONDS * 2 ** min(failures - 1, 6))

    async def run(self) -> None:
        self.health.running = True
        try:
            while True:
                await asyncio.to_thread(self.collect_once)
                await asyncio.sleep(self.delay_seconds())
        finally:
            self.health.running = False


_collector: TelemetryCollector | None = None
_startup_error: str | None = None


def start_collector() -> asyncio.Task | None:
    """Start collection when enabled. A bad setting is reported, not fatal."""

    global _collector, _startup_error
    _collector, _startup_error = None, None
    if not settings.SCADA_API_ENABLED:
        return None
    try:
        _collector = TelemetryCollector()
    except (ScadaApiError, ValueError) as exc:
        _startup_error = str(exc)
        logger.error("SCADA collection is not running: %s", exc)
        return None
    return asyncio.create_task(_collector.run(), name="scada-collector")


def collector_health() -> CollectorHealth:
    if _collector is not None:
        return _collector.health
    return CollectorHealth(enabled=settings.SCADA_API_ENABLED, last_error=_startup_error)
