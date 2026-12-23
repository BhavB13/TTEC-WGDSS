"""Sets WGDSS up as a Windows service, and takes it away again.

The service runs under its own account, ``NT SERVICE\\WGDSS``, which has no
password and may write only to the WGDSS data folder.
"""

from __future__ import annotations

import logging
import os
import stat
import subprocess
import sys
import time
from pathlib import Path

NAME = "WGDSS"
TITLE = "WGDSS decision support"
ACCOUNT = rf"NT SERVICE\{NAME}"
ADMINISTRATORS, SYSTEM = "S-1-5-32-544", "S-1-5-18"
INSTALLERS = "S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464"
STILL_THERE, NOT_THERE = 1072, 1060

logger = logging.getLogger(__name__)


class SetupProblem(RuntimeError):
    pass


def _tool(name: str) -> str:
    return str(Path(os.environ["SystemRoot"]) / "System32" / name)


def _run(tool: str, *arguments: str, allowed: tuple[int, ...] = (0,)) -> int:
    done = subprocess.run(
        [_tool(tool), *arguments], capture_output=True, text=True, errors="replace"
    )
    if done.returncode not in allowed:
        text = " ".join((done.stdout + done.stderr).split())[:400]
        raise SetupProblem(f"{tool} {arguments[0]} failed ({done.returncode}): {text}")
    return done.returncode


def service_exists() -> bool:
    return _run("sc.exe", "query", NAME, allowed=(0, NOT_THERE)) == 0


def install(data: Path, https_port: int) -> None:
    program = Path(sys.executable)
    if not service_exists():
        _create(program)
    else:
        _run("sc.exe", "config", NAME, "binPath=", f'"{program}" service', "start=", "delayed-auto")
    _run("sc.exe", "description", NAME, "Live grid picture, demand forecast and advice. Read-only.")
    # Start again after a failure: 5 s, 30 s, then every minute.
    _run(
        "sc.exe", "failure", NAME, "reset=", "86400",
        "actions=", "restart/5000/restart/30000/restart/60000",
    )
    _run("sc.exe", "failureflag", NAME, "1")
    protect(data)
    open_firewall(program, https_port)


def _create(program: Path) -> None:
    for _ in range(20):
        code = _run(
            "sc.exe", "create", NAME, "binPath=", f'"{program}" service',
            "DisplayName=", TITLE, "start=", "delayed-auto", "obj=", ACCOUNT,
            allowed=(0, STILL_THERE),
        )
        if code == 0:
            return
        time.sleep(1)  # Windows is still removing the old one
    raise SetupProblem("Windows has not finished removing the old service. Restart and try again")


def protect(data: Path) -> None:
    """Only administrators and the service may open the data folder."""

    if data.exists():
        _refuse_planted(data)
    data.mkdir(parents=True, exist_ok=True)
    folder = str(data)
    _run("icacls.exe", folder, "/setowner", f"*{ADMINISTRATORS}", "/T", "/C", "/L", "/Q")
    # Anything already inside loses its own rules and takes the folder's.
    _run("icacls.exe", folder, "/reset", "/T", "/C", "/L", "/Q")
    _run(
        "icacls.exe", folder, "/inheritance:r", "/grant:r",
        f"*{SYSTEM}:(OI)(CI)F", f"*{ADMINISTRATORS}:(OI)(CI)F", f"{ACCOUNT}:(OI)(CI)M", "/Q",
    )


def _refuse_planted(data: Path) -> None:
    """Any user can make folders in ProgramData, so an unknown one is not trusted."""

    import win32security

    attributes = os.lstat(data).st_file_attributes
    owner = win32security.ConvertSidToStringSid(
        win32security.GetFileSecurity(
            str(data), win32security.OWNER_SECURITY_INFORMATION
        ).GetSecurityDescriptorOwner()
    )
    service = win32security.ConvertSidToStringSid(
        win32security.LookupAccountName(None, ACCOUNT)[0]
    )
    trusted = owner in (ADMINISTRATORS, SYSTEM, INSTALLERS, service)
    if attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT or not trusted:
        raise SetupProblem(
            f"{data} was made by an ordinary user. Check it, then move or delete it, "
            "and run the installer again"
        )


def open_firewall(program: Path, port: int) -> None:
    close_firewall()
    _run(
        "netsh.exe", "advfirewall", "firewall", "add", "rule", f"name={NAME}", "dir=in",
        "action=allow", "protocol=TCP", f"localport={port}", f"program={program}",
        "profile=domain,private",
    )


def close_firewall() -> None:
    _run("netsh.exe", "advfirewall", "firewall", "delete", "rule", f"name={NAME}", allowed=(0, 1))


def start() -> None:
    """Start the service, and wait until WGDSS really answers."""

    from app.server import startup

    found = startup.read()
    # An earlier answer says nothing about this start.
    if _state() != _RUNNING or (found and found.state == startup.FAILED):
        startup.forget()
    _run("sc.exe", "start", NAME, allowed=(0, 1056))
    problem = startup.wait()
    if problem:
        raise SetupProblem(problem)


# Windows' own numbers for the state of a service.
_STOPPED, _RUNNING = 1, 4


def _state() -> int:
    import win32serviceutil

    return win32serviceutil.QueryServiceStatus(NAME)[1]


def stop(seconds: float = 45) -> None:
    if not service_exists():
        return
    if _state() != _STOPPED:
        _run("sc.exe", "stop", NAME, allowed=(0, 1061, 1062))
    until = time.monotonic() + seconds
    while _state() != _STOPPED:
        if time.monotonic() > until:
            raise SetupProblem("The WGDSS service did not stop")
        time.sleep(0.5)


def uninstall() -> None:
    """Remove the service and firewall rule. The data stays."""

    stop()
    if service_exists():
        _run("sc.exe", "delete", NAME, allowed=(0, STILL_THERE))
    close_firewall()


def run_as_service() -> None:
    """Called by Windows, never by a person."""

    import servicemanager
    import win32service
    import win32serviceutil

    from app.server import startup
    from app.server.supervisor import Supervisor

    class Service(win32serviceutil.ServiceFramework):
        _svc_name_ = NAME
        _svc_display_name_ = TITLE

        def __init__(self, args) -> None:
            super().__init__(args)
            self.supervisor = Supervisor([sys.executable, "serve"], startup.ended)

        def SvcStop(self) -> None:
            self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING, waitHint=30_000)
            self.supervisor.stop()

        SvcShutdown = SvcStop

        def SvcDoRun(self) -> None:
            try:
                self.supervisor.run()
            except Exception:
                logger.exception("The WGDSS service failed")
                # Ending without a proper stop makes Windows start it again.
                os._exit(1)

    servicemanager.Initialize()
    servicemanager.PrepareToHostSingle(Service)
    servicemanager.StartServiceCtrlDispatcher()
