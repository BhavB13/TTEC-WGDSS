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
import zipfile
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from app.core import editable
from app.core.config import DATA_DIR, settings
from app.telemetry.clock import to_local, utc_now

logger = logging.getLogger(__name__)

DATABASE_NAME = "wgdss.db"
SETTINGS_NAME = "settings.json"
KEEP = {"daily": 14, "upgrade": 3}
QUIET_HOUR = 3
_NAME = re.compile(r"wgdss-(daily|upgrade)-(\d{8}-\d{6})\.zip")


class BackupProblem(RuntimeError):
    """A copy could not be made or used. The message is for the administrator."""


@dataclass
class BackupHealth:
    problem: str | None = None


health = BackupHealth()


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
    source, now = database_path(), utc_now()
    try:
        folder().mkdir(parents=True, exist_ok=True)
        size = source.stat().st_size
        if shutil.disk_usage(source.parent).free < 2 * size + 100_000_000:
            raise BackupProblem("There is not enough free disk space for a backup")
        copy = source.with_name(f"backup-{os.getpid()}.tmp")
        target = folder() / f"wgdss-{kind}-{now:%Y%m%d-%H%M%S}.zip"
        unfinished = target.with_suffix(".part")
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
            os.replace(unfinished, target)
        finally:
            copy.unlink(missing_ok=True)
            unfinished.unlink(missing_ok=True)
        for _, path in existing(kind)[: -KEEP[kind]]:
            path.unlink(missing_ok=True)
    except (OSError, sqlite3.Error, zipfile.BadZipFile) as exc:
        raise BackupProblem(f"The backup failed ({type(exc).__name__}: {exc})") from exc
    logger.info("Backup made: %s", target.name)
    return target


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


def restore(archive: Path) -> Path | None:
    """Put a backup in place. WGDSS must be stopped. Returns where the old data went."""

    target = database_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    incoming = target.with_name("restore.tmp")
    try:
        with zipfile.ZipFile(archive) as file:
            with file.open(DATABASE_NAME) as packed, open(incoming, "wb") as out:
                shutil.copyfileobj(packed, out, 1 << 20)
            saved = json.loads(file.read(SETTINGS_NAME))
        _check(incoming)
        kept = _set_aside(target)
        os.replace(incoming, target)
    except (OSError, KeyError, ValueError, sqlite3.Error, zipfile.BadZipFile) as exc:
        raise BackupProblem(f"Nothing was restored ({type(exc).__name__}: {exc})") from exc
    finally:
        incoming.unlink(missing_ok=True)
    if DATA_DIR is not None:
        # Passwords and keys are not in a backup, so the present ones stay.
        secrets = {k: v for k, v in editable.read_saved().items() if k in editable.SECRETS}
        editable.write_saved({k: v for k, v in saved.items() if k in editable.NAMES} | secrets)
    return kept


def _set_aside(target: Path) -> Path | None:
    if not target.exists():
        return None
    # Fold the write-ahead file in, so that one file holds everything.
    try:
        with closing(sqlite3.connect(target)) as database:
            database.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    except sqlite3.DatabaseError:
        logger.warning("The present database is damaged. It is kept as it is")
    kept = target.with_name(f"wgdss-before-restore-{utc_now():%Y%m%d-%H%M%S}.db")
    os.replace(target, kept)
    for ending in ("-wal", "-shm"):
        extra = target.with_name(target.name + ending)
        if extra.exists():
            os.replace(extra, kept.with_name(kept.name + ending))
    return kept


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
