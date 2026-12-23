"""Brings the database up to this version of WGDSS, with a backup first."""

from __future__ import annotations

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
    config = Config()
    config.set_main_option("script_location", str(SCRIPTS).replace("%", "%%"))
    scripts = ScriptDirectory.from_config(config)
    with engine.connect() as connection:
        present = MigrationContext.configure(connection).get_current_revision()
        used = bool(engine.dialect.get_table_names(connection))
    engine.dispose()
    if present == scripts.get_current_head():
        return
    if present is None and used:
        raise SchemaProblem("The database was not made by WGDSS's installer or launcher")
    if present is not None and present not in {item.revision for item in scripts.walk_revisions()}:
        raise SchemaProblem(
            "The database was made by a newer WGDSS. Install that version again, "
            "or restore the backup made before the upgrade"
        )
    copy = backup.make("upgrade") if present else None
    try:
        command.upgrade(config, "head")
    except Exception:
        engine.dispose()
        if copy is not None:
            # Half-finished changes would stop the next try as well.
            _put_back(copy, path)
        raise
    engine.dispose()
    logger.info("Database brought up to date")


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
