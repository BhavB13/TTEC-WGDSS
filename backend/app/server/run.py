"""Runs WGDSS: one program, one address for this computer and one for the others."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import secrets
import select
import signal
import socket
import ssl
import threading
import time
from dataclasses import dataclass
from datetime import datetime

import uvicorn

from app.access.accounts import AccountStore
from app.core.config import DATA_DIR, settings
from app.database.engine import engine
from app.server import backup, certificate, schema, startup
from app.server.exits import FAILED, RESTART, STOPPED, SUPERVISED

logger = logging.getLogger(__name__)
# Lets a page tell a WGDSS that has started again from the one before it.
INSTANCE = secrets.token_hex(8)


@dataclass
class ServerHealth:
    """What the System tab shows about the encrypted address."""

    https_address: str | None = None
    https_problem: str | None = None
    fingerprint: str | None = None
    certificate_expires: datetime | None = None
    own_certificate: bool = False


health = ServerHealth()
_stop: asyncio.Event | None = None
_restart = False


def restart_soon() -> bool:
    """Start again with the saved settings. False when nothing would start it again."""

    global _restart
    if _stop is None or not os.environ.get(SUPERVISED):
        return False
    _restart = True
    # Leaves time for the answer to reach the browser.
    asyncio.get_running_loop().call_later(0.5, _stop.set)
    return True


class _Server(uvicorn.Server):
    """Two servers share one process, so neither may take over its signals."""

    @contextlib.contextmanager
    def capture_signals(self):
        yield


def _server(app, **options) -> _Server:
    return _Server(
        uvicorn.Config(
            app,
            log_config=None,
            access_log=False,
            # Only a direct connection counts as this computer.
            proxy_headers=False,
            server_header=False,
            # Open live streams would otherwise hold up a stop for ever.
            timeout_graceful_shutdown=5,
            **options,
        )
    )


def _listen(host: str, port: int) -> socket.socket:
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if os.name == "nt":
            # Without this another program could share the port and read traffic.
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((host, port))
    except OSError:
        listener.close()
        raise
    return listener


def serve() -> int:
    """Run until told to stop. The result tells the supervisor what to do next."""

    from app.server.lock import AlreadyRunning, only_one

    try:
        with only_one():
            startup.tell(startup.STARTING)
            try:
                if backup.finish_restore():
                    return RESTART  # its settings are read at the start
                schema.prepare()
                return asyncio.run(_serve_and_leave())
            except Exception as exc:
                logger.exception("WGDSS could not start")
                startup.tell(startup.FAILED, str(exc) or type(exc).__name__)
    except AlreadyRunning as exc:
        logger.error("%s", exc)
    return FAILED


async def _serve_and_leave() -> int:
    code = await _serve()
    if code != FAILED:
        # Everything is closed. Python would still wait for work in other threads,
        # and training can take minutes. SQLite drops a change cut short here.
        await asyncio.to_thread(engine.dispose)
        logging.shutdown()
        os._exit(code)
    return code


async def _serve() -> int:
    global _stop, _restart
    from app.main import app

    _stop, _restart = asyncio.Event(), False
    loop = asyncio.get_running_loop()
    _watch_for_stop(loop, _stop)

    local = _server(app)
    try:
        listener = _listen("127.0.0.1", settings.HTTP_PORT)
    except OSError as exc:
        problem = f"Port {settings.HTTP_PORT} is taken by another program ({exc})"
        logger.error("%s", problem)
        startup.tell(startup.FAILED, problem)
        return FAILED
    main = asyncio.create_task(local.serve(sockets=[listener]))
    shared = asyncio.create_task(_serve_others(app))
    copies = asyncio.create_task(backup.keep_backups())
    stopping = asyncio.create_task(_stop.wait())
    ready = asyncio.create_task(_tell_when_ready(local))
    await asyncio.wait({main, stopping}, return_when=asyncio.FIRST_COMPLETED)

    failed = not stopping.done()
    for task in (copies, stopping, ready):
        task.cancel()
    # The encrypted address goes first, because the other one owns the shared work.
    _others.should_exit = True
    if not _others.started:
        shared.cancel()
    await asyncio.gather(shared, copies, stopping, ready, return_exceptions=True)
    local.should_exit = True
    await asyncio.gather(main, return_exceptions=True)
    if failed:
        logger.error("WGDSS stopped by itself")
        startup.tell(startup.FAILED, "WGDSS stopped by itself. wgdss.log says why")
        return FAILED
    return RESTART if _restart else STOPPED


async def _tell_when_ready(server: uvicorn.Server) -> None:
    while not server.started:
        await asyncio.sleep(0.1)
    await asyncio.to_thread(startup.tell, startup.READY)


class _NotStarted:
    started = False
    should_exit = False


_others: uvicorn.Server | _NotStarted = _NotStarted()


async def _serve_others(app) -> None:
    """The encrypted address. It waits for an administrator, and never stops the rest."""

    global _others
    try:
        while not await asyncio.to_thread(AccountStore().any_admin):
            await asyncio.sleep(1)
        found = await asyncio.to_thread(certificate.current, (DATA_DIR or _here()) / "tls")
        health.fingerprint, health.own_certificate = found.fingerprint, found.own
        health.certificate_expires = found.expires
        server = _server(
            app,
            lifespan="off",
            ssl_certfile=str(found.cert_path),
            ssl_keyfile=str(found.key_path),
        )
        server.config.load()
        server.config.ssl.minimum_version = ssl.TLSVersion.TLSv1_2
        listener = _listen("0.0.0.0", settings.HTTPS_PORT)
        _others = server
        name = (certificate.host_names() or ["this-computer"])[0]
        health.https_address = f"https://{name}:{settings.HTTPS_PORT}"
        await server.serve(sockets=[listener])
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.exception("Other computers cannot reach WGDSS")
        health.https_address = None
        health.https_problem = f"The address for other computers did not start ({exc})"


def _here():
    return backup.database_path().parent


def _supervisor_is_there() -> bool:
    """Look at the pipe without reading it.

    On Windows a waiting read blocks everything else that touches the standard input.
    Many libraries do so while they load, and then the whole program stands still.
    """

    if os.name == "nt":
        import msvcrt

        import pywintypes
        import win32pipe

        try:
            win32pipe.PeekNamedPipe(msvcrt.get_osfhandle(0), 0)
        except (OSError, pywintypes.error):
            return False
        return True
    try:
        return not select.select([0], [], [], 0)[0] or bool(os.read(0, 1))
    except (OSError, ValueError):
        return False


def _watch_for_stop(loop: asyncio.AbstractEventLoop, stop: asyncio.Event) -> None:
    def tell(*_) -> None:
        with contextlib.suppress(RuntimeError):  # already finished
            loop.call_soon_threadsafe(stop.set)

    if os.environ.get(SUPERVISED):
        # The supervisor holds the other end. It closes when the supervisor stops
        # or dies, so WGDSS never runs on alone.
        def wait() -> None:
            while _supervisor_is_there():
                time.sleep(0.25)
            tell()

        threading.Thread(target=wait, daemon=True, name="supervisor-watch").start()
        signal.signal(signal.SIGINT, signal.SIG_IGN)  # Ctrl+C reaches the supervisor
    else:
        signal.signal(signal.SIGINT, tell)
        signal.signal(signal.SIGTERM, tell)
