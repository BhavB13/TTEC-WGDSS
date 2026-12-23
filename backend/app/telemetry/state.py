"""One answer to "can I trust what is on the screen right now?"."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from app.core.config import Settings, settings
from app.telemetry.clock import utc_now
from app.telemetry.fields import DEMAND, FIELDS, REQUIRED_LIVE_FIELDS
from app.telemetry.store import SIMULATOR_SOURCE, TelemetryStore


class DataState(StrEnum):
    LIVE = "LIVE"
    DELAYED = "DELAYED"
    # Nothing recent enough to act on. Only earlier days can be shown.
    REPLAY = "REPLAY"


@dataclass(frozen=True)
class FieldState:
    field: str
    state: DataState
    value: float | None
    observed_at: datetime | None
    age_seconds: int | None
    quality: str | None
    # Set when a newer reading exists but was not trusted.
    held_back: tuple[str, ...] = ()


@dataclass(frozen=True)
class TelemetryState:
    state: DataState
    as_of: datetime
    fields: dict[str, FieldState]
    reason: str
    # Readings came from the WGDSS simulator, not from T&TEC.
    simulated: bool = False


def telemetry_state(
    store: TelemetryStore | None = None,
    now: datetime | None = None,
    config: Settings = settings,
) -> TelemetryState:
    store = store or TelemetryStore(config=config)
    now = now or utc_now()
    fields = {name: _field_state(store, name, now, config) for name in FIELDS}
    if fields[DEMAND].state is DataState.REPLAY:
        state, reason = DataState.REPLAY, "No recent system demand reading from SCADA"
    else:
        held = [name for name in REQUIRED_LIVE_FIELDS if fields[name].held_back]
        late = [
            name
            for name in REQUIRED_LIVE_FIELDS
            if fields[name].state is not DataState.LIVE and name not in held
        ]
        state = DataState.DELAYED if held or late else DataState.LIVE
        reasons = []
        if held:
            reasons.append("Newest reading not trusted yet: " + ", ".join(held))
        if late:
            reasons.append("Late readings: " + ", ".join(late))
        reason = "; ".join(reasons) or "All grid readings are up to date"
    return TelemetryState(
        state=state,
        as_of=now,
        fields=fields,
        reason=reason,
        simulated=store.collected_source() == SIMULATOR_SOURCE,
    )


def _field_state(
    store: TelemetryStore, name: str, now: datetime, config: Settings
) -> FieldState:
    usable, newest = store.latest(name, now)
    held_back: tuple[str, ...] = ()
    if newest is not None and (usable is None or newest.observed_at > usable.observed_at):
        held_back = tuple(json.loads(newest.flags)) or (newest.status.lower(),)
    if usable is None:
        return FieldState(name, DataState.REPLAY, None, None, None, None, held_back)
    age = int((now - usable.observed_at).total_seconds())
    # A held-back reading may be the first sign of a real event, so the older
    # value must not look current.
    if age <= config.TELEMETRY_LIVE_MAX_AGE_SECONDS and not held_back:
        state = DataState.LIVE
    elif age <= config.TELEMETRY_DELAYED_MAX_AGE_SECONDS:
        state = DataState.DELAYED
    else:
        state = DataState.REPLAY
    return FieldState(
        name, state, usable.value, usable.observed_at, age, usable.status, held_back
    )
