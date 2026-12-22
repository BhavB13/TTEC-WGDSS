"""A stand-in SCADA API for development and testing.

This is NOT an AspenTech OSI interface. It serves synthetic or replayed values
in WGDSS's neutral layout and can misbehave on request.
"""

from __future__ import annotations

import hashlib
import math
import secrets
import threading
from collections.abc import Callable
from dataclasses import dataclass, fields
from datetime import datetime, timedelta

from fastapi import FastAPI, Header, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict

from app.telemetry.client import SIMULATOR_HEADER
from app.telemetry.clock import hour_floor, to_local, to_utc_naive, utc_now
from app.telemetry.fields import AVAILABLE, DEMAND, ONLINE, SPIN, TEMPERATURE, tag_map

# Typical T&TEC-like daily shape, invented for testing.
_SHAPE = (
    1040, 1005, 980, 962, 955, 955, 960, 996, 1060, 1120, 1165, 1197,
    1218, 1229, 1228, 1216, 1192, 1183, 1215, 1240, 1225, 1187, 1136, 1086,
)


@dataclass
class Faults:
    offline: bool = False
    # Readings newer than this are withheld, then appear later.
    delay_seconds: int = 0
    # Readings in these periods never existed.
    lost_from: datetime | None = None
    lost_until: datetime | None = None
    frozen_since: datetime | None = None
    spike_at: datetime | None = None
    spike_value: float = 0.0
    bad_quality_since: datetime | None = None


class FaultRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    offline: bool | None = None
    delay_seconds: int | None = None
    frozen_since: datetime | None = None
    spike_at: datetime | None = None
    spike_value: float | None = None
    bad_quality_since: datetime | None = None


class ScadaSimulator:
    def __init__(
        self,
        clock: Callable[[], datetime] = utc_now,
        history: dict[datetime, float] | None = None,
        interval_seconds: int = 60,
    ) -> None:
        self.clock = clock
        self.history = history or {}
        self.interval = timedelta(seconds=interval_seconds)
        self.faults = Faults()
        self.lock = threading.Lock()

    def _hourly_demand(self, hour: datetime) -> float:
        if self.history:
            # Replay recorded hours as if they were happening today: same hour
            # of the week, taken from the end of the recording.
            last = max(self.history)
            weeks = math.ceil((hour - last) / timedelta(days=7)) if hour > last else 0
            value = self.history.get(hour - timedelta(days=7 * weeks))
            if value is not None:
                return value
        local = to_local(hour)
        weekend = -35.0 if local.weekday() >= 5 else 0.0
        return _SHAPE[local.hour] + weekend

    def value(self, name: str, moment: datetime) -> float:
        middle = hour_floor(moment) + timedelta(minutes=30)
        other = middle + timedelta(hours=1 if moment >= middle else -1)
        weight = abs((moment - middle).total_seconds()) / 3600
        demand = (
            self._hourly_demand(hour_floor(middle)) * (1 - weight)
            + self._hourly_demand(hour_floor(other)) * weight
        )
        demand += _noise("demand", moment) * 4
        if name == DEMAND:
            return round(demand, 2)
        if name == TEMPERATURE:
            local = to_local(moment)
            hour = local.hour + local.minute / 60
            return round(28.5 + 3.3 * math.cos((hour - 14) / 24 * 2 * math.pi) + _noise(name, moment) * 0.2, 2)
        online = 60 * math.ceil((demand + 75) / 60)
        if name == ONLINE:
            return float(online)
        if name == SPIN:
            return round(online - demand - 5 + _noise(name, moment), 2)
        if name == AVAILABLE:
            return 1650.0
        raise KeyError(name)

    def readings(self, tags: list[str], start: datetime, end: datetime) -> list[dict[str, object]]:
        with self.lock:
            faults = Faults(**{item.name: getattr(self.faults, item.name) for item in fields(Faults)})
        names = {tag: name for name, tag in tag_map().items()}
        newest = min(end, self.clock() - timedelta(seconds=faults.delay_seconds))
        step = self.interval.total_seconds()
        origin = datetime(2000, 1, 1)
        moment = origin + self.interval * math.ceil((start - origin).total_seconds() / step)
        rows: list[dict[str, object]] = []
        while moment <= newest:
            lost = (
                faults.lost_from is not None
                and faults.lost_until is not None
                and faults.lost_from <= moment < faults.lost_until
            )
            if not lost:
                for tag in tags:
                    if tag not in names:
                        continue
                    name = names[tag]
                    shown = moment
                    if faults.frozen_since and moment > faults.frozen_since:
                        shown = faults.frozen_since
                    value = self.value(name, shown)
                    if name == DEMAND and faults.spike_at == moment:
                        value = faults.spike_value
                    bad = faults.bad_quality_since is not None and moment >= faults.bad_quality_since
                    rows.append(
                        {
                            "tag": tag,
                            "timestamp": moment.isoformat() + "Z",
                            "value": value,
                            "quality": "Bad" if bad else "Good",
                            "unit": "C" if name == TEMPERATURE else "MW",
                        }
                    )
            moment += self.interval
        return rows


def _noise(name: str, moment: datetime) -> float:
    """Repeatable noise in [-1, 1], so the same time always reads the same."""

    digest = hashlib.sha256(f"{name}{moment.isoformat()}".encode()).digest()
    return int.from_bytes(digest[:4], "big") / 0x7FFFFFFF - 1


def create_app(simulator: ScadaSimulator, token: str, page_size: int = 5000) -> FastAPI:
    app = FastAPI(title="WGDSS SCADA simulator (not a real SCADA interface)")

    def authorise(header: str | None) -> None:
        if not secrets.compare_digest((header or "").encode(), f"Bearer {token}".encode()):
            raise HTTPException(401, "Unauthorised")

    @app.get("/readings")
    def readings(
        tags: str,
        start: datetime,
        end: datetime,
        response: Response,
        cursor: int = Query(default=0, ge=0),
        authorization: str | None = Header(default=None),
    ) -> dict[str, object]:
        authorise(authorization)
        # Lets WGDSS label everything it collects from here as simulated.
        response.headers[SIMULATOR_HEADER] = "true"
        if simulator.faults.offline:
            raise HTTPException(503, "Simulated outage")
        rows = simulator.readings(tags.split(","), to_utc_naive(start), to_utc_naive(end))
        following = cursor + page_size
        return {
            "readings": rows[cursor:following],
            "next_cursor": str(following) if following < len(rows) else None,
        }

    @app.post("/faults")
    def set_faults(
        request: FaultRequest, authorization: str | None = Header(default=None)
    ) -> dict[str, object]:
        """Simulator only: replace the current faults."""

        authorise(authorization)
        values = request.model_dump(exclude_none=True)
        for name, value in values.items():
            if isinstance(value, datetime):
                values[name] = to_utc_naive(value)
        with simulator.lock:
            simulator.faults = Faults(**values)
        return values

    return app
