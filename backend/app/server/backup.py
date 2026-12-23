"""Copies of the database that can be put back.

A backup is a ZIP holding the database and the settings, without passwords and
keys. SQLite copies a database correctly while it is in use.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import shutil
import sqlite3
import threading
import time
import zipfile
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from app.core import editable
from app.core.config import DATA_DIR, settings
from app.core.files import write_whole
from app.telemetry.clock import to_local, utc_now

logger = logging.getLogger(__name__)

DATABASE_NAME = "wgdss.db"
SETTINGS_NAME = "settings.json"
KEEP_AS = "keep-as.txt"
STAGING, READY = "restore-unfinished", "restore-ready"
UPGRADING = "upgrading.json"
KEEP = {"daily": 14, "upgrade": 3}
QUIET_HOUR = 3
_NAME = re.compile(r"wgdss-(daily|upgrade)-(\d{8}-\d{6})\.zip")


class BackupProblem(RuntimeError):
    """A copy could not be made or used. The message is for the administrator."""


@dataclass
class BackupHealth:
    problem: str | None = None


health = BackupHealth()
# The nightly backup and one asked for by hand must not share files.
_one_at_a_time = threading.Lock()


def database_path() -> Path:
    prefix = "sqlite:///"
    if not settings.DATABASE_URL.startswith(prefix):
        raise BackupProblem("Back up this database with its own tools")
    return Path(settings.DATABASE_URL.removeprefix(prefix)).resolve()


def folder() -> Path:
    if settings.BACKUP_DIR:
        return Path(settings.BACKUP_DIR)
    return (DATA_DIR or database_path().parent) / "backups"


def existing(kind: str = "daily") -> list[tuple[datetime, Path]]:
    """Backups with the time they were made (UTC), oldest first."""

    found = []
    if folder().is_dir():
        for path in folder().iterdir():
            match = _NAME.fullmatch(path.name)
            if match and match[1] == kind:
                found.append((datetime.strptime(match[2], "%Y%m%d-%H%M%S"), path))
    return sorted(found)


def make(kind: str = "daily") -> Path:
    with _one_at_a_time:
        return _make(kind)


def _make(kind: str) -> Path:
    source = database_path()
    try:
        folder().mkdir(parents=True, exist_ok=True)
        _clear_leftovers(source)
        size = source.stat().st_size
        if shutil.disk_usage(source.parent).free < 2 * size + 100_000_000:
            raise BackupProblem("There is not enough free disk space for a backup")
        copy = source.with_name(f"backup-{os.getpid()}.tmp")
        unfinished = folder() / f"wgdss-{kind}-{os.getpid()}.part"
        try:
            copy.unlink(missing_ok=True)
            with closing(sqlite3.connect(source)) as old, closing(sqlite3.connect(copy)) as new:
                old.backup(new, pages=2000, sleep=0.01)
                new.execute("PRAGMA journal_mode=DELETE")
            _check(copy)
            with zipfile.ZipFile(unfinished, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as file:
                file.write(copy, DATABASE_NAME)
                file.writestr(SETTINGS_NAME, json.dumps(_settings_without_secrets()))
            with zipfile.ZipFile(unfinished) as file:
                if file.testzip() is not None:
                    raise BackupProblem("The backup could not be read back")
            target = _name(unfinished, kind)
        finally:
            copy.unlink(missing_ok=True)
            unfinished.unlink(missing_ok=True)
        for _, path in existing(kind)[: -KEEP[kind]]:
            path.unlink(missing_ok=True)
    except (OSError, sqlite3.Error, zipfile.BadZipFile) as exc:
        raise BackupProblem(f"The backup failed ({type(exc).__name__}: {exc})") from exc
    logger.info("Backup made: %s", target.name)
    return target


def _name(unfinished: Path, kind: str) -> Path:
    """Give a finished backup its name, never one that is in use."""

    at = utc_now()
    while True:
        target = folder() / f"wgdss-{kind}-{at:%Y%m%d-%H%M%S}.zip"
        try:
            if not target.exists():
                # On Windows this refuses to replace a file made in the meantime.
                os.rename(unfinished, target)
                return target
        except FileExistsError:
            pass
        at += timedelta(seconds=1)


def _name_to_keep(target: Path) -> str:
    at = utc_now()
    while True:
        name = f"wgdss-before-restore-{at:%Y%m%d-%H%M%S}.db"
        if not target.with_name(name).exists():
            return name
        at += timedelta(seconds=1)


def _clear_leftovers(source: Path) -> None:
    """A backup cut short by a power failure leaves a file as big as the database."""

    old = time.time() - 24 * 3600
    for path in [*source.parent.glob("backup-*.tmp"), *folder().glob("wgdss-*.part")]:
        if path.stat().st_mtime < old:
            path.unlink(missing_ok=True)


def _settings_without_secrets() -> dict[str, object]:
    if DATA_DIR is None:
        return {}
    return {
        name: value for name, value in editable.read_saved().items() if name not in editable.SECRETS
    }


def _check(path: Path) -> None:
    with closing(sqlite3.connect(path)) as database:
        if database.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise BackupProblem("The database copy is damaged")
        if not database.execute(
            "SELECT 1 FROM sqlite_master WHERE name = 'telemetry_raw'"
        ).fetchone():
            raise BackupProblem("The file does not hold a WGDSS database")


@dataclass(frozen=True)
class Restored:
    kept: Path | None  # where the replaced database went
    scada_password_forgotten: bool


def restore(archive: Path) -> Restored:
    """Put a backup in place. WGDSS must be stopped.

    Everything is made ready in a folder of its own first. Giving that folder its
    final name is the point of no return: from then on ``finish_restore`` completes
    the work, at the next start if need be.
    """

    target = database_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = target.with_name(STAGING)
    try:
        finish_restore()
        shutil.rmtree(staging, ignore_errors=True)
        staging.mkdir()
        with zipfile.ZipFile(archive) as file:
            with file.open(DATABASE_NAME) as packed, open(staging / DATABASE_NAME, "wb") as out:
                shutil.copyfileobj(packed, out, 1 << 20)
            saved = json.loads(file.read(SETTINGS_NAME))
        if not isinstance(saved, dict):
            raise BackupProblem("The backup's settings cannot be read")
        _check(staging / DATABASE_NAME)
        _end_sign_ins(staging / DATABASE_NAME)
        forgotten = False
        if DATA_DIR is not None:
            joined, forgotten = editable.restored(saved)
            write_whole(staging / SETTINGS_NAME, json.dumps(joined, indent=2).encode())
        kept = _name_to_keep(target) if target.exists() else ""
        write_whole(staging / KEEP_AS, kept.encode())
        if kept:
            _fold(target)
        os.rename(staging, target.with_name(READY))
    except (OSError, KeyError, ValueError, sqlite3.Error, zipfile.BadZipFile) as exc:
        raise BackupProblem(f"Nothing was restored ({type(exc).__name__}: {exc})") from exc
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    try:
        finish_restore()
    except OSError as exc:
        raise BackupProblem(
            f"The restore is not finished ({exc}). WGDSS finishes it when it starts"
        ) from exc
    return Restored(target.with_name(kept) if kept else None, forgotten)


def finish_restore() -> bool:
    """Complete a restore that was made ready. Every step may be done twice."""

    target = database_path()
    ready = target.with_name(READY)
    if not ready.is_dir():
        return False
    # The database it would put back is being replaced.
    target.with_name(UPGRADING).unlink(missing_ok=True)
    if (ready / DATABASE_NAME).exists():
        kept = (ready / KEEP_AS).read_text("utf-8")
        for ending in ("-wal", "-shm", ""):
            old = target.with_name(target.name + ending)
            if old.exists():
                os.replace(old, target.with_name(kept + ending))
        os.replace(ready / DATABASE_NAME, target)
    if DATA_DIR is not None and (ready / SETTINGS_NAME).exists():
        write_whole(DATA_DIR / SETTINGS_NAME, (ready / SETTINGS_NAME).read_bytes())
    shutil.rmtree(ready)
    logger.info("A backup was put in place")
    return True


def _end_sign_ins(path: Path) -> None:
    """Someone signed out since the backup must not be signed in again by it."""

    with closing(sqlite3.connect(path)) as database:
        if database.execute("SELECT 1 FROM sqlite_master WHERE name = 'sign_ins'").fetchone():
            database.execute("DELETE FROM sign_ins")
            database.commit()


def _fold(target: Path) -> None:
    """Fold the write-ahead file in, so that one file holds everything."""

    try:
        with closing(sqlite3.connect(target)) as database:
            database.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    except sqlite3.DatabaseError:
        logger.warning("The present database is damaged. It is kept as it is")


def due(now: datetime) -> bool:
    made = existing()
    if not made:
        return True
    age = now - made[-1][0]
    return age >= timedelta(hours=26) or (
        age >= timedelta(hours=20) and to_local(now).hour == QUIET_HOUR
    )


async def keep_backups(check_seconds: float = 600) -> None:
    while True:
        try:
            if await asyncio.to_thread(due, utc_now()):
                await asyncio.to_thread(make)
            health.problem = None
        except Exception as exc:  # tell the administrator and try again
            logger.exception("Backup failed")
            health.problem = str(exc)
        await asyncio.sleep(check_seconds)
