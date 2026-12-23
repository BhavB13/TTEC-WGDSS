# PyInstaller recipe. Use build.ps1, which also builds the web pages.
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).parent
BACKEND = ROOT / "backend"

a = Analysis(
    [str(BACKEND / "app" / "server" / "__main__.py")],
    pathex=[str(BACKEND)],
    datas=[
        (str(ROOT / "frontend" / "dist"), "web"),
        (str(BACKEND / "alembic" / "env.py"), "migrations"),
        *[
            (str(path), "migrations/versions")
            for path in (BACKEND / "alembic" / "versions").glob("*.py")
        ],
    ],
    hiddenimports=[
        *collect_submodules("app"),
        *collect_submodules("uvicorn"),
        # Loaded by name when the service starts and when migrations run.
        "win32timezone",
        "servicemanager",
        "logging.config",
        "sqlalchemy.dialects.sqlite",
        "tzdata",
    ],
    excludes=["tkinter", "matplotlib", "IPython", "pytest", "psycopg2", "PIL", "pandas"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="WGDSS",
    console=True,
    upx=False,
    version=str(Path(SPECPATH) / "build" / "version.txt"),
)
COLLECT(exe, a.binaries, a.datas, upx=False, name="WGDSS")
