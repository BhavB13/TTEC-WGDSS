"""Makes sure only one WGDSS uses a database at a time."""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager

from app.server.backup import database_path


class AlreadyRunning(RuntimeError):
    pass


@contextmanager
def only_one() -> Iterator[None]:
    """The system lets go of the lock even if WGDSS is killed."""

    path = database_path().with_name("wgdss.lock")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+b") as file:
        try:
            _lock(file)
        except OSError:
            raise AlreadyRunning("WGDSS is already running. Stop it first") from None
        yield


def _lock(file) -> None:
    if os.name == "nt":
        import msvcrt

        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
