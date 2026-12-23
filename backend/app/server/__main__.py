"""The WGDSS program.

  WGDSS run                    run it in this window, for a trial
  WGDSS backup                 make a backup now
  WGDSS stop, WGDSS start      stop or start the installed service
  WGDSS restore FILE           put a backup back (stop WGDSS first)
  WGDSS reset-password NAME    set a new password for an account
  WGDSS simulator              run the practice SCADA on this computer
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
DEFAULT_PORT = 8100


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="WGDSS", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", metavar="command")
    for name in ("run", "serve", "service", "backup", "install", "stop", "start", "uninstall"):
        commands.add_parser(name)
    commands.add_parser("restore").add_argument("file", type=Path)
    reset = commands.add_parser("reset-password")
    reset.add_argument("name")
    reset.add_argument("--from-input", action="store_true", help="read the password from input")
    simulator = commands.add_parser("simulator")
    simulator.add_argument("--port", type=int, default=DEFAULT_PORT)
    chosen = parser.parse_args(arguments)
    if chosen.command is None:
        parser.print_help()
        return 0
    # Settings are read when the rest of WGDSS is loaded, so this comes first.
    if FROZEN:
        os.environ.setdefault(
            "WGDSS_DATA_DIR", str(Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "WGDSS")
        )
    return _do(chosen)


def _do(chosen: argparse.Namespace) -> int:
    from app.core.logging_config import configure_logging

    command = chosen.command
    if command == "serve":
        configure_logging("wgdss")
        from app.server.run import serve

        return serve()
    if command == "service":
        configure_logging("service")
        from app.server.windows import run_as_service

        run_as_service()
        return 0
    if command == "run":
        configure_logging("service")
        return _run()
    if command == "simulator":
        return _simulate(chosen.port)
    try:
        return _tools(chosen)
    except (RuntimeError, ValueError, OSError) as exc:
        print(f"{exc}", file=sys.stderr)
        return 1


def _run() -> int:
    from app.core.config import settings
    from app.server import startup
    from app.server.supervisor import Supervisor

    program = [sys.executable] if FROZEN else [sys.executable, "-m", "app.server"]
    supervisor = Supervisor([*program, "serve"], startup.ended)
    print(f"WGDSS opens at http://127.0.0.1:{settings.HTTP_PORT}. Press Ctrl+C to stop it.")
    try:
        supervisor.run()
    except KeyboardInterrupt:
        pass  # the child has been asked to finish
    return 0


def _simulate(port: int) -> int:
    import uvicorn

    from app.simulator.scada_api import ScadaSimulator, create_app

    token = os.environ.get("SCADA_SIMULATOR_TOKEN", "simulator-only")
    print(f"Practice SCADA at http://127.0.0.1:{port}/readings, token {token}. Ctrl+C stops it.")
    uvicorn.run(create_app(ScadaSimulator(), token), host="127.0.0.1", port=port)
    return 0


def _tools(chosen: argparse.Namespace) -> int:
    from app.core.config import DATA_DIR, settings

    if chosen.command in ("install", "uninstall", "stop", "start"):
        from app.server import windows

        if chosen.command == "install":
            windows.install(DATA_DIR, settings.HTTPS_PORT)
        else:
            getattr(windows, chosen.command)()
        return 0

    from app.server import backup

    if chosen.command == "backup":
        print(f"Backup made: {backup.make()}")
    elif chosen.command == "restore":
        from app.server.lock import only_one

        with only_one():
            done = backup.restore(chosen.file)
        print("Restored. Everyone has to sign in again.")
        if done.scada_password_forgotten:
            print(
                "This backup reads SCADA from another address, so the saved SCADA password "
                "was removed and collecting is off. Enter it again on the System tab."
            )
        if done.kept:
            print(f"The data that was here before is kept in {done.kept}")
    elif chosen.command == "reset-password":
        from app.access.accounts import AccountStore

        store = AccountStore()
        name = chosen.name.strip().lower()
        found = next((item for item in store.all() if item.username == name), None)
        if found is None:
            raise ValueError(f"There is no account named {name}")
        if chosen.from_input:
            # PowerShell may put an invisible mark in front of what it sends.
            password = sys.stdin.buffer.readline().decode("utf-8-sig").rstrip("\r\n")
        else:
            password = getpass.getpass("New password: ")
            if getpass.getpass("Again: ") != password:
                raise ValueError("The two passwords differ")
        store.change(found.id, "Server administrator", active=True, password=password)
        print("The password is changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
