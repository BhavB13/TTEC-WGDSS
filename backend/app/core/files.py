from __future__ import annotations

import os
import time
from pathlib import Path


def write_whole(path: Path, data: bytes) -> None:
    """Replace a file so that a power cut leaves the old one or the new one."""

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{os.getpid()}.new")
    try:
        with open(temporary, "wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        _replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _replace(new: Path, path: Path, seconds: float = 3) -> None:
    """Windows refuses while another program, or a virus scanner, has the file open."""

    until = time.monotonic() + seconds
    while True:
        try:
            os.replace(new, path)
            return
        except PermissionError:
            if time.monotonic() > until:
                raise
            time.sleep(0.02)
