"""Builds the live picture once and pushes it to every open screen."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator, Callable
from contextlib import suppress

from app.operations.overview import Overview
from app.telemetry.clock import to_local, utc_now

logger = logging.getLogger(__name__)

BUILD_SECONDS = 5
# Screens treat silence for much longer than this as a lost connection.
BEAT_SECONDS = 10
# Without a rebuild for this long the picture is no longer trustworthy.
STUCK_SECONDS = 30


class LiveHub:
    def __init__(self, build: Callable[[], Overview]) -> None:
        self.build = build
        self.version = 0
        self.body: str | None = None
        self.problem: str | None = None
        self._changed = asyncio.Condition()
        self._building = asyncio.Lock()
        self._sampled = time.monotonic()
        self._nudge = asyncio.Event()

    async def refresh(self) -> None:
        """Rebuild now. Everyone is told only when something changed."""

        async with self._building:
            await self._refresh()

    async def _refresh(self) -> None:
        started = time.monotonic()
        was_stuck = started - self._sampled > STUCK_SECONDS
        try:
            body = (await asyncio.to_thread(self.build)).model_dump_json()
            problem = None
        except Exception:  # screens must learn that updates have stopped
            logger.exception("Could not build the live picture")
            body, problem = self.body, "WGDSS could not update its live picture"
        # Freshness counts from when the readings were looked at, not from when a
        # slow build finished.
        self._sampled = started
        if was_stuck or body != self.body or problem != self.problem:
            async with self._changed:
                self.body, self.problem = body, problem
                self.version += 1
                self._changed.notify_all()

    async def run(self) -> None:
        while True:
            self._nudge.clear()
            await self.refresh()
            with suppress(TimeoutError):
                await asyncio.wait_for(self._nudge.wait(), BUILD_SECONDS)

    def nudge(self) -> None:
        """Rebuild soon. Never waits, so a slow build cannot hold up a save."""

        self._nudge.set()

    def message(self) -> str:
        """One update. The server time lets a screen show correct ages."""

        problem = self.problem
        if time.monotonic() - self._sampled > STUCK_SECONDS:
            problem = "WGDSS has stopped updating its live picture"
        if problem is not None or self.body is None:
            data = json.dumps({"problem": problem or "WGDSS is starting", **self._time()})
            return f"event: problem\ndata: {data}\n\n"
        head = json.dumps(self._time())[1:-1]
        return f'event: overview\ndata: {{{head}, "overview": {self.body}}}\n\n'

    def beat(self) -> str:
        if time.monotonic() - self._sampled > STUCK_SECONDS:
            return self.message()
        return f"event: beat\ndata: {json.dumps(self._time())}\n\n"

    async def subscribe(self, beat_seconds: float = BEAT_SECONDS) -> AsyncIterator[str]:
        """A slow screen skips to the newest picture instead of falling behind."""

        seen = self.version
        yield self.message()
        while True:
            try:
                async with asyncio.timeout(beat_seconds):
                    async with self._changed:
                        await self._changed.wait_for(lambda seen=seen: self.version != seen)
            except TimeoutError:
                yield self.beat()
                continue
            seen = self.version
            yield self.message()

    @staticmethod
    def _time() -> dict[str, str]:
        return {"server_time": to_local(utc_now()).isoformat()}
