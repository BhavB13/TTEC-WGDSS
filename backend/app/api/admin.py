"""The state of the program itself, and the settings page."""

from __future__ import annotations

import asyncio
import shutil
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.access.accounts import AccountStore
from app.access.guard import Admin
from app.core import editable
from app.core.config import DATA_DIR
from app.core.version import VERSION
from app.server import backup, run
from app.telemetry.client import ScadaApiClient, ScadaApiError
from app.telemetry.clock import to_local, utc_now
from app.telemetry.fields import FIELDS, tag_map

router = APIRouter(prefix="/admin")
TEST_PERIOD = timedelta(hours=1)
LOW_DISK_BYTES = 5_000_000_000


class ProgramStatus(BaseModel):
    version: str
    # False when WGDSS runs from its source, where the settings page is read-only.
    installed: bool
    database_bytes: int | None
    free_bytes: int | None
    low_disk: bool
    last_backup: datetime | None
    backup_folder: str | None
    backup_problem: str | None
    https_address: str | None
    https_problem: str | None
    fingerprint: str | None
    own_certificate: bool
    certificate_expires: datetime | None


class SettingsView(BaseModel):
    # Differs after a restart, so the page knows that its changes are in use.
    instance: str
    values: dict[str, object]
    secrets_set: dict[str, bool]
    fixed: list[str]
    tags: dict[str, str]


class SettingsChange(BaseModel):
    changes: dict[str, object]


class Kept(BaseModel):
    instance: str
    changed: list[str]
    restarting: bool


class TestedField(BaseModel):
    field: str
    tag: str
    readings: int
    newest_at: datetime | None
    newest_value: float | None


class ScadaTest(BaseModel):
    simulated: bool
    malformed: int
    other_tags: list[str]
    fields: list[TestedField]


@router.get("/status", response_model=ProgramStatus)
async def get_program_status(person: Admin) -> ProgramStatus:
    return await asyncio.to_thread(_status)


def _status() -> ProgramStatus:
    size = free = last = place = None
    try:
        path = backup.database_path()
        size, free = path.stat().st_size, shutil.disk_usage(path.parent).free
        place, made = str(backup.folder()), backup.existing()
        last = to_local(made[-1][0]) if made else None
    except (backup.BackupProblem, OSError):
        pass  # shown as unknown
    server = run.health
    expires = server.certificate_expires
    return ProgramStatus(
        version=VERSION,
        installed=DATA_DIR is not None,
        database_bytes=size,
        free_bytes=free,
        low_disk=free is not None and free < max(LOW_DISK_BYTES, 3 * (size or 0)),
        last_backup=last,
        backup_folder=place,
        backup_problem=backup.health.problem,
        https_address=server.https_address,
        https_problem=server.https_problem,
        fingerprint=server.fingerprint,
        own_certificate=server.own_certificate,
        certificate_expires=expires,
    )


@router.get("/settings", response_model=SettingsView)
async def get_settings(person: Admin) -> SettingsView:
    return SettingsView(
        instance=run.INSTANCE,
        values=editable.shown(),
        secrets_set={
            name: bool(getattr(editable.settings, name)) for name in sorted(editable.SECRETS)
        },
        fixed=editable.fixed_elsewhere(),
        tags=tag_map(),
    )


@router.put("/settings", response_model=Kept)
async def change_settings(person: Admin, change: SettingsChange) -> Kept:
    """Keep the changes and start WGDSS again, which takes a few seconds."""

    try:
        changed = await asyncio.to_thread(editable.keep, change.changes)
    except editable.SettingsProblem as exc:
        raise HTTPException(422, str(exc)) from exc
    if changed:
        # Names only: a value could be a password.
        await asyncio.to_thread(
            AccountStore().note, person.name, "Changed settings: " + ", ".join(changed)
        )
    return Kept(
        instance=run.INSTANCE,
        changed=changed,
        restarting=bool(changed) and run.restart_soon(),
    )


@router.post("/settings/test-scada", response_model=ScadaTest)
async def test_scada(person: Admin, change: SettingsChange) -> ScadaTest:
    """Read the last hour with these settings, without keeping anything."""

    try:
        return await asyncio.to_thread(_test_scada, change.changes)
    except (editable.SettingsProblem, ScadaApiError) as exc:
        raise HTTPException(422, str(exc)) from exc


def _test_scada(changes: dict[str, object]) -> ScadaTest:
    wanted = editable.candidate({**changes, "SCADA_API_ENABLED": True})
    tags, now = tag_map(wanted), utc_now()
    batch = ScadaApiClient(wanted).fetch(list(tags.values()), now - TEST_PERIOD, now)
    fields = []
    for name in FIELDS:
        found = [item for item in batch.readings if item.tag == tags[name]]
        newest = max(found, key=lambda item: item.observed_at, default=None)
        fields.append(
            TestedField(
                field=name,
                tag=tags[name],
                readings=len(found),
                newest_at=to_local(newest.observed_at) if newest else None,
                newest_value=newest.value if newest else None,
            )
        )
    others = {item.tag for item in batch.readings} - set(tags.values())
    return ScadaTest(
        simulated=batch.simulated,
        malformed=batch.malformed,
        other_tags=sorted(others)[:20],
        fields=fields,
    )


@router.post("/backup", response_model=ProgramStatus)
async def back_up_now(person: Admin) -> ProgramStatus:
    try:
        await asyncio.to_thread(backup.make)
    except backup.BackupProblem as exc:
        raise HTTPException(503, str(exc)) from exc
    backup.health.problem = None
    return await asyncio.to_thread(_status)
