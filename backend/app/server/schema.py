"""Brings the database up to this version of WGDSS, with a backup first."""

from __future__ import annotations

import json
import logging
import shutil
import sqlite3
import zipfile
from contextlib import closing
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory

from app.core.files import write_whole
from app.database.engine import engine
from app.server import backup

logger = logging.getLogger(__name__)
_ROOT = Path(__file__).resolve().parents[2]
# The packed program keeps them under another name, away from the alembic library.
SCRIPTS = next(path for path in (_ROOT / "migrations", _ROOT / "alembic") if path.is_dir())


class SchemaProblem(RuntimeError):
    pass


def prepare() -> None:
    path = backup.database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    earlier = _undo_unfinished(path)
    config = Config()
    config.set_main_option("script_location", str(SCRIPTS).replace("%", "%%"))
    scripts = ScriptDirectory.from_config(config)
    with engine.connect() as connection:
        present = MigrationContext.configure(connection).get_current_revision()
        used = bool(engine.dialect.get_table_names(connection))
    engine.dispose()
    marker = path.with_name(backup.UPGRADING)
    if present == scripts.get_current_head():
        marker.unlink(missing_ok=True)
        return
    if present is None and used:
        raise SchemaProblem("The database was not made by WGDSS's installer or launcher")
    if present is not None and present not in {item.revision for item in scripts.walk_revisions()}:
        raise SchemaProblem(
            "The database was made by a newer WGDSS. Install that version again, "
            "or restore the backup made before the upgrade"
        )
    # A second try on the same database uses the backup of the first. Otherwise a
    # fault that stays would push out the backups worth having.
    copy = earlier or (backup.make("upgrade") if present else None)
    write_whole(marker, json.dumps({"backup": str(copy) if copy else None}).encode())
    try:
        command.upgrade(config, "head")
    except Exception as exc:
        engine.dispose()
        _undo_unfinished(path)
        raise SchemaProblem(
            f"The database could not be brought up to date ({type(exc).__name__}: {exc}). "
            "It is back as it was before"
        ) from exc
    engine.dispose()
    marker.unlink()
    logger.info("Database brought up to date")


def _undo_unfinished(path: Path) -> Path | None:
    """Undo an upgrade that failed or was cut short, for example by a power failure.

    Half-finished changes would stop the next try as well. This happens once: after
    it, the database may be repaired or used again, and that must not be undone.
    Returns the backup if the database is still exactly as that backup.
    """

    marker = path.with_name(backup.UPGRADING)
    if not marker.exists():
        return None
    noted = json.loads(marker.read_text("utf-8"))
    if noted["backup"] is None:
        # The database was new and held nothing yet.
        for ending in ("-wal", "-shm", ""):
            path.with_name(path.name + ending).unlink(missing_ok=True)
        marker.unlink()
        return None
    copy = Path(noted["backup"])
    if "undone" in noted:
        return copy if noted["undone"] == _state(path) and copy.exists() else None
    try:
        _put_back(copy, path)
    except (OSError, KeyError, sqlite3.Error, zipfile.BadZipFile) as exc:
        raise SchemaProblem(
            f"An upgrade was cut short, and its backup {copy} cannot be used ({exc}). "
            "Restore another backup"
        ) from exc
    write_whole(marker, json.dumps({"backup": str(copy), "undone": _state(path)}).encode())
    logger.warning("An unfinished upgrade was undone")
    return copy


def _state(path: Path) -> list[int]:
    found = path.stat()
    log = path.with_name(path.name + "-wal")
    return [found.st_size, found.st_mtime_ns, log.stat().st_size if log.exists() else 0]


def _put_back(copy: Path, path: Path) -> None:
    unpacked = path.with_name("restore.tmp")
    try:
        with zipfile.ZipFile(copy) as file, file.open(backup.DATABASE_NAME) as packed:
            with open(unpacked, "wb") as out:
                shutil.copyfileobj(packed, out, 1 << 20)
        with closing(sqlite3.connect(unpacked)) as old, closing(sqlite3.connect(path)) as new:
            old.backup(new)
    finally:
        unpacked.unlink(missing_ok=True)
