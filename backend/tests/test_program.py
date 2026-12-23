"""Settings page, backups, upgrades, certificate and the supervisor."""

import io
import json
import os
import sqlite3
import subprocess
import sys
import threading
import time
import zipfile
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.api import admin
from app.core import editable
from app.core.config import settings
from app.core.editable import SettingsProblem
from app.server import backup, certificate, pages
from app.server.exits import RESTART
from app.server.supervisor import Supervisor
from app.telemetry.client import RawReading, ReadingBatch
from app.telemetry.fields import DEMAND

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setattr(editable, "DATA_DIR", tmp_path)
    monkeypatch.setattr(backup, "DATA_DIR", tmp_path)
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite:///{(tmp_path / 'wgdss.db').as_posix()}")
    for name in editable.NAMES:
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def make_database(path: Path, value: int = 1) -> None:
    with closing(sqlite3.connect(path)) as database:
        database.execute("PRAGMA journal_mode=WAL")
        database.execute("CREATE TABLE IF NOT EXISTS telemetry_raw (value INTEGER)")
        database.execute("INSERT INTO telemetry_raw VALUES (?)", (value,))
        database.commit()


def values(path: Path) -> list[int]:
    with closing(sqlite3.connect(path)) as database:
        return [row[0] for row in database.execute("SELECT value FROM telemetry_raw")]


# -- settings --------------------------------------------------------------


def test_settings_are_checked_before_they_are_kept(data):
    for changes, words in (
        ({"CAPACITY_RISK_REQUIRED_RESERVE_MW": -1}, "RESERVE"),
        ({"CAPACITY_RISK_WATCH_PROBABILITY_THRESHOLD": 0.9}, "rise in that order"),
        ({"CAPACITY_PLAN_HEAVY_BLOCKS_MW": "60,big"}, "big is not a size"),
        ({"FORECAST_EXTRA_HOLIDAY_DATES": "25/12/2026"}, "not a date"),
        ({"SCADA_API_ENABLED": True, "SCADA_API_URL": "http://scada.example/x"}, "https"),
        ({"SCADA_API_ENABLED": True, "SCADA_API_URL": "ftp://x"}, "http"),
        ({"SCADA_API_TAG_MAP_JSON": json.dumps({DEMAND: ""})}, "tag"),
        ({"SCADA_API_TAG_MAP_JSON": "[1]"}, "pair field names"),
        ({"BACKUP_DIR": "backups"}, "full path"),
        ({"DATABASE_URL": "sqlite:///elsewhere.db"}, "DATABASE_URL"),
    ):
        with pytest.raises(SettingsProblem, match=words):
            editable.keep(changes)
    assert not (data / "settings.json").exists()


def test_only_changed_settings_are_stored(data):
    changed = editable.keep(
        {"CAPACITY_RISK_REQUIRED_RESERVE_MW": 45, "CAPACITY_PLAN_SMALL_STARTABLE_COUNT": 3}
    )
    assert changed == ["CAPACITY_RISK_REQUIRED_RESERVE_MW"]
    assert json.loads((data / "settings.json").read_text()) == {
        "CAPACITY_RISK_REQUIRED_RESERVE_MW": 45.0
    }


def test_passwords_are_never_shown(data, monkeypatch):
    monkeypatch.setattr(settings, "SCADA_API_TOKEN", "very-secret")
    view = admin.SettingsView(
        values=editable.shown(), secrets_set={"SCADA_API_TOKEN": True}, fixed=[], tags={}
    )
    assert "very-secret" not in view.model_dump_json()
    assert not editable.SECRETS & set(editable.shown())


def test_a_saved_password_is_not_sent_to_a_new_address(data, monkeypatch):
    monkeypatch.setattr(settings, "SCADA_API_URL", "https://scada.example/readings")
    monkeypatch.setattr(settings, "SCADA_API_AUTH_MODE", "bearer")
    monkeypatch.setattr(settings, "SCADA_API_TOKEN", "very-secret")
    for changes in (
        {"SCADA_API_URL": "https://other.example/readings"},
        {"SCADA_API_ALLOW_INSECURE_HTTP": True},
    ):
        with pytest.raises(SettingsProblem, match="again for the new address"):
            admin._test_scada(changes)
    # The same server, or a password typed again, is fine.
    editable.candidate({"SCADA_API_URL": "https://scada.example/v2/readings"})
    editable.candidate(
        {"SCADA_API_URL": "https://other.example/readings", "SCADA_API_TOKEN": "new"}
    )


def test_settings_from_the_computer_cannot_be_changed_on_the_page(data, monkeypatch):
    monkeypatch.setenv("SCADA_API_URL", "https://scada.example/")
    with pytest.raises(SettingsProblem, match="stays as it is"):
        editable.keep({"SCADA_API_URL": "https://other.example/"})


def test_the_connection_test_explains_what_arrived(data, monkeypatch):
    asked = []

    class Client:
        def __init__(self, config):
            asked.append(config.SCADA_API_URL)

        def fetch(self, tags, start, end):
            assert end - start == timedelta(hours=1)
            return ReadingBatch(
                [
                    RawReading("DEMAND.TAG", end - timedelta(minutes=2), 1000.0, "1000"),
                    RawReading("DEMAND.TAG", end - timedelta(minutes=1), 1001.0, "1001"),
                    RawReading("SOMETHING.ELSE", end, 1.0, "1"),
                ],
                malformed=2,
            )

    monkeypatch.setattr(admin, "ScadaApiClient", Client)
    result = admin._test_scada(
        {
            "SCADA_API_URL": "https://scada.example/x",
            "SCADA_API_TAG_MAP_JSON": json.dumps({DEMAND: "DEMAND.TAG"}),
        }
    )
    found = {item.field: item for item in result.fields}
    assert (found[DEMAND].readings, found[DEMAND].newest_value) == (2, 1001.0)
    assert sum(item.readings for item in result.fields) == 2
    assert result.other_tags == ["SOMETHING.ELSE"] and result.malformed == 2
    assert asked == ["https://scada.example/x"] and not (data / "settings.json").exists()


def test_a_paid_weather_key_uses_the_paid_addresses():
    script = (
        "from app.core.config import settings as s;"
        "print(s.OPEN_METEO_BASE_URL, s.OPEN_METEO_PREVIOUS_RUNS_URL)"
    )
    env = {**os.environ, "OPEN_METEO_API_KEY": "k"}
    out = subprocess.run(
        [sys.executable, "-c", script], cwd=BACKEND, env=env, capture_output=True, text=True
    ).stdout.split()
    assert out == [
        "https://customer-api.open-meteo.com/v1/forecast",
        "https://customer-previous-runs-api.open-meteo.com/v1/forecast",
    ]


# -- backups ---------------------------------------------------------------


def test_a_backup_can_be_put_back(data):
    make_database(data / "wgdss.db", 1)
    editable.write_saved({"SCADA_API_TOKEN": "very-secret", "SCADA_API_POLL_SECONDS": 30})
    with closing(sqlite3.connect(data / "wgdss.db")) as busy:  # in use, as in real life
        busy.execute("INSERT INTO telemetry_raw VALUES (2)")
        busy.commit()
        made = backup.make()
    assert b"very-secret" not in made.read_bytes()
    with zipfile.ZipFile(made) as file:
        assert "very-secret" not in file.read("settings.json").decode()
    make_database(data / "wgdss.db", 3)
    editable.write_saved({"SCADA_API_TOKEN": "newer-secret", "SCADA_API_POLL_SECONDS": 90})
    kept = backup.restore(made)
    assert values(data / "wgdss.db") == [1, 2]
    assert values(kept) == [1, 2, 3]  # what was replaced is not lost
    assert editable.read_saved() == {"SCADA_API_TOKEN": "newer-secret", "SCADA_API_POLL_SECONDS": 30}


def test_a_bad_backup_changes_nothing(data):
    make_database(data / "wgdss.db", 1)
    other = io.BytesIO()
    with zipfile.ZipFile(other, "w") as file:
        file.writestr("wgdss.db", b"not a database" * 100)
        file.writestr("settings.json", "{}")
    for content in (b"rubbish", other.getvalue()):
        (data / "bad.zip").write_bytes(content)
        with pytest.raises(backup.BackupProblem):
            backup.restore(data / "bad.zip")
        assert values(data / "wgdss.db") == [1]
    assert sorted(path.name for path in data.glob("*.tmp")) == []


def test_old_backups_are_cleared_but_never_other_files(data):
    make_database(data / "wgdss.db")
    folder = data / "backups"
    folder.mkdir()
    for day in range(1, 21):
        (folder / f"wgdss-daily-202601{day:02}-030000.zip").touch()
    (folder / "wgdss-upgrade-20250101-000000.zip").touch()
    (folder / "my own copy.zip").touch()
    backup.make()
    names = sorted(path.name for path in folder.iterdir())
    assert len([name for name in names if "daily" in name]) == 14
    assert "my own copy.zip" in names and "wgdss-upgrade-20250101-000000.zip" in names


def test_backups_are_daily_at_a_quiet_time(data):
    now = datetime(2026, 6, 2, 7, 30)  # 3:30 in Trinidad
    assert backup.due(now)
    (data / "backups").mkdir()
    (data / "backups" / "wgdss-daily-20260601-071500.zip").touch()
    assert backup.due(now)
    assert not backup.due(now - timedelta(hours=6))
    assert backup.due(now + timedelta(hours=3))  # missed the quiet hour


# -- upgrades --------------------------------------------------------------


def in_new_process(script: str, folder: Path) -> str:
    env = {k: v for k, v in os.environ.items() if k not in ("DATABASE_URL", "FORECAST_MODEL_DIR")}
    done = subprocess.run(
        [sys.executable, "-c", script],
        cwd=BACKEND,
        env={**env, "WGDSS_DATA_DIR": str(folder)},
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr[-2000:]
    return done.stdout


OLD = """
from alembic import command
from alembic.config import Config
import sqlite3
from app.server import schema, backup
config = Config(); config.set_main_option("script_location", str(schema.SCRIPTS))
command.upgrade(config, "5143bd6a90b8")
with sqlite3.connect(backup.database_path()) as db:
    db.execute("INSERT INTO telemetry_raw (field, tag, observed_at, received_at, raw_value,"
               " raw_quality, unit, source) VALUES ('f','t','2026-01-01','2026-01-01','7','','','s')")
"""


def test_an_upgrade_keeps_the_data_and_makes_a_backup(tmp_path):
    in_new_process(OLD, tmp_path)
    in_new_process("from app.server import schema; schema.prepare(); schema.prepare()", tmp_path)
    with closing(sqlite3.connect(tmp_path / "wgdss.db")) as database:
        assert database.execute("SELECT raw_value FROM telemetry_raw").fetchall() == [("7",)]
        assert database.execute("SELECT count(*) FROM accounts").fetchone() == (0,)
    assert len(list((tmp_path / "backups").glob("wgdss-upgrade-*.zip"))) == 1


def test_a_failed_upgrade_leaves_the_old_database(tmp_path):
    script = OLD + """
def fail(config, target):
    with sqlite3.connect(backup.database_path()) as db:
        db.execute("DROP TABLE telemetry_raw")
    raise RuntimeError("half way")
schema.command.upgrade = fail
try:
    schema.prepare()
except RuntimeError as exc:
    print(exc)
with sqlite3.connect(backup.database_path()) as db:
    print(db.execute("SELECT raw_value FROM telemetry_raw").fetchall())
"""
    assert in_new_process(script, tmp_path).split("\n")[:2] == ["half way", "[('7',)]"]


def test_a_newer_database_is_refused_unharmed(tmp_path):
    script = OLD + """
with sqlite3.connect(backup.database_path()) as db:
    db.execute("UPDATE alembic_version SET version_num = 'from-the-future'")
try:
    schema.prepare()
except schema.SchemaProblem as exc:
    print(exc)
"""
    assert "newer WGDSS" in in_new_process(script, tmp_path)


# -- certificate and pages -------------------------------------------------


def test_the_certificate_is_kept_until_it_no_longer_fits(tmp_path, monkeypatch):
    monkeypatch.setattr(certificate, "host_names", lambda: ["wgdss-server"])
    first = certificate.current(tmp_path)
    assert first.own and len(first.fingerprint) == 95
    assert first.expires - datetime.now(timezone.utc) > timedelta(days=1800)
    assert certificate.current(tmp_path).fingerprint == first.fingerprint
    monkeypatch.setattr(certificate, "host_names", lambda: ["renamed-server"])
    assert certificate.current(tmp_path).fingerprint != first.fingerprint


def test_pages_are_served_with_the_right_caching(tmp_path, monkeypatch):
    import asyncio

    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<p>WGDSS</p>")
    (tmp_path / "assets" / "app-abc.js").write_text("1")
    (tmp_path.parent / "secret.txt").write_text("secret")
    monkeypatch.setenv("WGDSS_WEB_DIR", str(tmp_path))
    assert pages.folder() == tmp_path
    served = pages._Pages(directory=tmp_path, html=True)
    scope = {"type": "http", "method": "GET", "headers": [], "path": "/"}
    index = asyncio.run(served.get_response(".", scope))
    assert index.headers["Cache-Control"] == "no-cache"
    assert "default-src 'self'" in index.headers["Content-Security-Policy"]
    script = asyncio.run(served.get_response(str(Path("assets/app-abc.js")), scope))
    assert "immutable" in script.headers["Cache-Control"]
    with pytest.raises(Exception, match="404"):
        asyncio.run(served.get_response(str(Path("../secret.txt")), scope))


# -- supervisor ------------------------------------------------------------


def child(tmp_path: Path, body: str) -> list[str]:
    script = tmp_path / "child.py"
    script.write_text(f"import sys, pathlib\nlog = pathlib.Path({str(tmp_path / 'log')!r})\n{body}")
    return [sys.executable, "-I", str(script)]


def wait_for(check, seconds: float = 20) -> None:
    until = time.monotonic() + seconds
    while not check():
        assert time.monotonic() < until, "Nothing happened"
        time.sleep(0.05)


def test_wgdss_is_started_again_after_a_crash_or_new_settings(tmp_path, monkeypatch):
    monkeypatch.setattr("app.server.supervisor.FIRST_WAIT", 0.1)
    body = (
        "count = len(log.read_text()) if log.exists() else 0\n"
        "log.write_text('x' * (count + 1))\n"
        f"if count < 2: sys.exit([1, {RESTART}][count])\n"
        "sys.stdin.read()\n"
        "log.write_text('stopped cleanly')\n"
    )
    supervisor = Supervisor(child(tmp_path, body))
    thread = threading.Thread(target=supervisor.run)
    thread.start()
    wait_for(lambda: (tmp_path / "log").exists() and (tmp_path / "log").read_text() == "xxx")
    supervisor.stop()
    thread.join(20)
    assert not thread.is_alive()
    assert (tmp_path / "log").read_text() == "stopped cleanly"


def test_a_program_that_will_not_stop_is_ended(tmp_path, monkeypatch):
    monkeypatch.setattr("app.server.supervisor.STOP_SECONDS", 0.5)
    supervisor = Supervisor(child(tmp_path, "import time\nlog.write_text('up')\ntime.sleep(60)"))
    thread = threading.Thread(target=supervisor.run)
    thread.start()
    wait_for((tmp_path / "log").exists)
    supervisor.stop()
    thread.join(10)
    assert not thread.is_alive()


def test_only_one_wgdss_uses_a_database(data):
    from app.server.lock import AlreadyRunning, only_one

    with only_one():
        with pytest.raises(AlreadyRunning), only_one():
            pass
    with only_one():
        pass
