"""Keeps WGDSS running: starts it, and starts it again if it ends."""

from __future__ import annotations

import logging
import os
import subprocess
import threading
import time
from collections.abc import Callable

from app.server.exits import RESTART, SUPERVISED

logger = logging.getLogger(__name__)

STOP_SECONDS = 25
FIRST_WAIT, LONGEST_WAIT = 2.0, 60.0
# Running this long means the last start was fine.
SETTLED_SECONDS = 120


class Supervisor:
    def __init__(self, command: list[str], ended: Callable[[], None] = lambda: None) -> None:
        self.command = command
        self._ended = ended  # called each time WGDSS ends
        self._stop = threading.Event()

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        wait = FIRST_WAIT
        while not self._stop.is_set():
            started = time.monotonic()
            code = self._run_once()
            if self._stop.is_set():
                break
            if code == RESTART:
                logger.info("Starting again with the new settings")
                wait = FIRST_WAIT
                continue
            if time.monotonic() - started >= SETTLED_SECONDS:
                wait = FIRST_WAIT
            logger.error("WGDSS ended (code %s). Starting it again in %.0f s", code, wait)
            self._stop.wait(wait)
            wait = min(LONGEST_WAIT, wait * 2)

    def _run_once(self) -> int:
        child = subprocess.Popen(
            self.command,
            stdin=subprocess.PIPE,
            env={**os.environ, SUPERVISED: "1"},
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        logger.info("WGDSS started (process %s)", child.pid)
        try:
            while child.poll() is None and not self._stop.wait(0.5):
                pass
        finally:
            child.stdin.close()  # asks it to finish
            try:
                child.wait(STOP_SECONDS)
            except subprocess.TimeoutExpired:
                logger.error("WGDSS did not finish in time and was ended")
                child.kill()
                child.wait()
            self._ended()
        return child.returncode
