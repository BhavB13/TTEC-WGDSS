from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

from app.access.accounts import AccountStore
from app.access.guard import Admin
from app.forecasting.runner import history_added
from app.telemetry.clock import hour_floor, to_local, to_utc_naive, utc_now, TRINIDAD_TZ
from app.telemetry.collector import collector_health
from app.telemetry.fields import DEMAND, FIELDS, tag_map
from app.telemetry.state import telemetry_state
from app.telemetry.store import TelemetryStore
from app.telemetry.trend_export import NotAnExport, import_export

router = APIRouter(prefix="/telemetry")

MAX_READINGS_WINDOW = timedelta(days=2)
MAX_UPLOAD_BYTES = 100_000_000


class FieldStatus(BaseModel):
    field: str
    tag: str
    state: str
    value: float | None
    observed_at: datetime | None
    age_seconds: int | None
    quality: str | None
    held_back: list[str]
    accepted_readings: int
    rejected_readings: int


class CollectorStatus(BaseModel):
    enabled: bool
    running: bool
    last_attempt_at: datetime | None
    last_success_at: datetime | None
    consecutive_failures: int
    last_error: str | None
    malformed_records: int
    unknown_tags: int


class TelemetryStatus(BaseModel):
    state: str
    simulated: bool
    reason: str
    as_of: datetime
    fields: list[FieldStatus]
    collector: CollectorStatus
    missing_demand_hours_24h: list[datetime]


class Reading(BaseModel):
    observed_at: datetime
    value: float | None
    status: str
    flags: list[str]


class ImportResult(BaseModel):
    files: int
    first_hour: datetime
    last_hour: datetime
    hours_added: dict[str, int]
    notes: list[str]


def _status() -> TelemetryStatus:
    store = TelemetryStore()
    now = utc_now()
    current = telemetry_state(store, now)
    counts, tags, health = store.counts(), tag_map(), collector_health()
    return TelemetryStatus(
        state=current.state,
        simulated=current.simulated,
        reason=current.reason,
        as_of=to_local(now),
        fields=[
            FieldStatus(
                field=name,
                tag=tags[name],
                state=item.state,
                value=item.value,
                observed_at=to_local(item.observed_at) if item.observed_at else None,
                age_seconds=item.age_seconds,
                quality=item.quality,
                held_back=list(item.held_back),
                accepted_readings=sum(
                    counts.get(name, {}).get(key, 0) for key in ("GOOD", "UNCERTAIN")
                ),
                rejected_readings=counts.get(name, {}).get("REJECTED", 0),
            )
            for name, item in current.fields.items()
        ],
        collector=CollectorStatus(
            enabled=health.enabled,
            running=health.running,
            last_attempt_at=to_local(health.last_attempt_at) if health.last_attempt_at else None,
            last_success_at=to_local(health.last_success_at) if health.last_success_at else None,
            consecutive_failures=health.consecutive_failures,
            last_error=health.last_error,
            malformed_records=health.malformed_records,
            unknown_tags=health.unknown_tags,
        ),
        missing_demand_hours_24h=[
            to_local(hour)
            for hour in store.missing_hours(
                DEMAND, hour_floor(now) - timedelta(hours=24), hour_floor(now)
            )
        ],
    )


@router.get("/status", response_model=TelemetryStatus)
async def get_status() -> TelemetryStatus:
    return await asyncio.to_thread(_status)


@router.get("/readings", response_model=list[Reading])
async def get_readings(
    field: str = Query(description="One of: " + ", ".join(FIELDS)),
    start: datetime = Query(description="Times without an offset are Trinidad time"),
    end: datetime = Query(),
) -> list[Reading]:
    """Cleaned readings, including rejected ones and the reasons."""

    if field not in FIELDS:
        raise HTTPException(404, "Unknown telemetry field")
    first, last = to_utc_naive(start, TRINIDAD_TZ), to_utc_naive(end, TRINIDAD_TZ)
    if last <= first or last - first > MAX_READINGS_WINDOW:
        raise HTTPException(422, "Choose a period of up to two days")
    rows = await asyncio.to_thread(TelemetryStore().readings, field, first, last)
    return [
        Reading(
            observed_at=to_local(row.observed_at),
            value=row.value,
            status=row.status,
            flags=json.loads(row.flags),
        )
        for row in rows
    ]


@router.post("/import", response_model=ImportResult)
async def import_history(request: Request, person: Admin) -> ImportResult:
    """Add an original trend export. The body is the CSV or ZIP file itself."""

    content = bytearray()
    async for chunk in request.stream():
        content += chunk
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "The file is larger than 100 MB. Add it in parts")
    try:
        done = await asyncio.to_thread(
            import_export, "The file", bytes(content), TelemetryStore()
        )
    except NotAnExport as exc:
        raise HTTPException(422, str(exc)) from exc
    history_added()
    await asyncio.to_thread(
        AccountStore().note, person.name, f"Added SCADA exports ({done.files} files)"
    )
    return ImportResult(
        files=done.files,
        first_hour=to_local(done.first_hour),
        last_hour=to_local(done.last_hour),
        hours_added=done.hours_added,
        notes=done.notes,
    )
