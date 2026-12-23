"""Tells the installer and ``WGDSS start`` how the last start went.

Windows calls a service started as soon as its process exists. That says nothing
about whether the database could be opened or the port was free.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path

from app.core.files import write_whole
from app.server.backup import database_path

STARTING, READY, FAILED = "starting", "ready", "failed"
# A large database can take minutes to back up and upgrade.
FIRST_SIGN_SECONDS, LONGEST_SECONDS = 90, 1200

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Startup:
    state: str
    problem: str = ""


def _path() -> Path:
    return database_path().with_name("startup.json")


def tell(state: str, problem: str = "") -> None:
    try:
        write_whole(_path(), json.dumps({"state": state, "problem": problem}).encode())
    except OSError:
        logger.warning("The start could not be reported", exc_info=True)


def forget() -> None:
    _path().unlink(missing_ok=True)


def ended() -> None:
    """The process that answered is gone. What it said no longer holds."""

    found = read()
    if found and found.state == READY:
        tell(STARTING)


def read() -> Startup | None:
    try:
        return Startup(**json.loads(_path().read_text("utf-8")))
    except (OSError, ValueError, TypeError):
        return None  # not there yet, or being replaced


def wait(first: float = FIRST_SIGN_SECONDS, longest: float = LONGEST_SECONDS) -> str | None:
    """What went wrong, or None once WGDSS answers. Call ``forget`` before starting it."""

    began = time.monotonic()
    while True:
        found, waited = read(), time.monotonic() - began
        if found and found.state == READY:
            return None
        if found and found.state == FAILED:
            return found.problem
        if waited > (longest if found else first):
            return "WGDSS did not answer in time. service.log and wgdss.log may say why"
        time.sleep(0.3)
