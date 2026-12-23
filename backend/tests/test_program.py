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
        instance="x", values=editable.shown(), secrets_set={"SCADA_API_TOKEN": True}, fixed=[], tags={}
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
    kept = backup.restore(made).kept
    assert values(data / "wgdss.db") == [1, 2]
    assert values(kept) == [1, 2, 3]  # what was replaced is not lost
    assert editable.read_saved() == {"SCADA_API_TOKEN": "newer-secret", "SCADA_API_POLL_SECONDS": 30}


def test_a_restore_ends_sign_ins(data):
    make_database(data / "wgdss.db")
    with closing(sqlite3.connect(data / "wgdss.db")) as database:
        database.execute("CREATE TABLE sign_ins (token_hash TEXT)")
        database.execute("INSERT INTO sign_ins VALUES ('left since')")
        database.commit()
    backup.restore(backup.make())
    with closing(sqlite3.connect(data / "wgdss.db")) as database:
        assert database.execute("SELECT count(*) FROM sign_ins").fetchone() == (0,)


def test_a_restore_never_joins_a_password_with_another_address(data):
    make_database(data / "wgdss.db")
    old = {"SCADA_API_URL": "https://old.example/r", "SCADA_API_ENABLED": True}
    editable.write_saved({**old, "SCADA_API_TOKEN": "old-secret"})
    made = backup.make()
    editable.write_saved(
        {
            "SCADA_API_URL": "https://new.example/r",
            "SCADA_API_ENABLED": True,
            "SCADA_API_TOKEN": "new-secret",
            "OPEN_METEO_API_KEY": "weather-key",
        }
    )
    assert backup.restore(made).scada_password_forgotten
    assert editable.read_saved() == {
        "SCADA_API_URL": "https://old.example/r",
        "SCADA_API_ENABLED": False,
        "OPEN_METEO_API_KEY": "weather-key",
    }


def test_a_restore_knows_of_passwords_set_on_the_server_computer(data, monkeypatch):
    make_database(data / "wgdss.db")
    editable.write_saved({"SCADA_API_URL": "https://old.example/r", "SCADA_API_ENABLED": True})
    made = backup.make()
    editable.write_saved({"SCADA_API_URL": "https://new.example/r", "SCADA_API_ENABLED": True})
    monkeypatch.setenv("SCADA_API_TOKEN", "from-the-server")
    monkeypatch.setenv("SCADA_API_ENABLED", "true")
    with pytest.raises(backup.BackupProblem, match="Remove SCADA_API_ENABLED"):
        backup.restore(made)
    assert editable.read_saved()["SCADA_API_URL"] == "https://new.example/r"
    monkeypatch.delenv("SCADA_API_ENABLED")
    assert backup.restore(made).scada_password_forgotten
    assert editable.read_saved()["SCADA_API_ENABLED"] is False


def test_a_restore_keeps_what_belongs_to_this_server(data):
    make_database(data / "wgdss.db")
    editable.write_saved(
        {"HTTPS_PORT": 1, "TELEMETRY_RULES_JSON": "{}", "SCADA_API_POLL_SECONDS": 30}
    )
    made = backup.make()
    here = {"HTTPS_PORT": 9443, "TLS_CERT_PATH": "C:/certificates/wgdss.pem"}
    editable.write_saved({**here, "SCADA_API_POLL_SECONDS": 90})
    backup.restore(made)
    assert editable.read_saved() == {
        **here, "TELEMETRY_RULES_JSON": "{}", "SCADA_API_POLL_SECONDS": 30
    }


def test_nothing_is_overwritten_within_one_second(data, monkeypatch):
    monkeypatch.setattr(backup, "utc_now", lambda: datetime(2026, 6, 1, 7, 0, 0))
    make_database(data / "wgdss.db", 1)
    made = [backup.make(), backup.make()]
    assert made[0] != made[1]
    kept = [backup.restore(made[0]).kept, backup.restore(made[1]).kept]
    assert kept[0] != kept[1] and all(values(path) == [1] for path in kept)


def test_a_restore_cut_short_anywhere_is_finished_at_the_next_start(data, monkeypatch):
    """Fails at each file operation in turn. The data is never missing or mixed."""

    make_database(data / "wgdss.db", 1)
    editable.write_saved({"SCADA_API_POLL_SECONDS": 30})
    made = backup.make()
    monkeypatch.setattr("app.core.files.time.sleep", lambda _: time.monotonic())
    real = {name: getattr(os, name) for name in ("replace", "rename")}
    finished = cut = 0
    for fail_at in range(1, 30):
        for path in data.glob("wgdss.db*"):
            path.unlink()
        make_database(data / "wgdss.db", 2)
        editable.write_saved({"SCADA_API_POLL_SECONDS": 90})
        calls = 0

        def step(name):
            def run(*args, **kwargs):
                nonlocal calls
                calls += 1
                if calls >= fail_at:  # nothing works any more
                    raise PermissionError("cut short")
                return real[name](*args, **kwargs)

            return run

        for name in real:
            monkeypatch.setattr(os, name, step(name))
        try:
            backup.restore(made)
            finished += 1
        except backup.BackupProblem as exc:
            cut += 1
            unfinished = "not finished" in str(exc)
        for name in real:
            monkeypatch.setattr(os, name, real[name])
        if finished:
            break
        assert backup.finish_restore() == unfinished
        now = (values(data / "wgdss.db"), editable.read_saved()["SCADA_API_POLL_SECONDS"])
        assert now == (([1], 30) if unfinished else ([2], 90))
        assert not backup.finish_restore()
    assert finished and cut >= 5


def test_backups_at_the_same_moment_do_not_share_files(data):
    make_database(data / "wgdss.db")
    made, wrong = [], []

    def work():
        try:
            made.append(backup.make())
        except Exception as exc:
            wrong.append(exc)

    threads = [threading.Thread(target=work) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert not wrong and len(set(made)) == 4
    for path in made:
        with zipfile.ZipFile(path) as file:
            assert file.testzip() is None
    assert not list(data.rglob("*.tmp")) and not list(data.rglob("*.part"))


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
db.close()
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
    db.close()
    raise RuntimeError("half way")
schema.command.upgrade = fail
try:
    schema.prepare()
except RuntimeError as exc:
    print(exc)
db = sqlite3.connect(backup.database_path())
print(db.execute("SELECT raw_value FROM telemetry_raw").fetchall())
db.close()
"""
    first, rows = in_new_process(script, tmp_path).split("\n")[:2]
    assert "half way" in first and "back as it was" in first
    assert rows == "[('7',)]"
    # The next try works, and uses the first backup again.
    in_new_process("from app.server import schema; schema.prepare()", tmp_path)
    with closing(sqlite3.connect(tmp_path / "wgdss.db")) as database:
        assert database.execute("SELECT raw_value FROM telemetry_raw").fetchall() == [("7",)]
        assert database.execute("SELECT count(*) FROM accounts").fetchone() == (0,)
    assert len(list((tmp_path / "backups").glob("wgdss-upgrade-*.zip"))) == 1
    assert not (tmp_path / "upgrading.json").exists()


def test_a_repair_after_a_failed_upgrade_is_not_undone(tmp_path):
    script = OLD + """
with sqlite3.connect(backup.database_path()) as db:
    db.execute("CREATE TABLE accounts (in_the_way INTEGER)")
"""
    in_new_process(script, tmp_path)
    again = """
from app.server import schema
try:
    schema.prepare()
except schema.SchemaProblem as exc:
    print("failed", exc)
"""
    for _ in range(3):
        assert "already exists" in in_new_process(again, tmp_path)
    copies = tmp_path / "backups"
    assert len(list(copies.glob("wgdss-upgrade-*.zip"))) == 1
    with closing(sqlite3.connect(tmp_path / "wgdss.db")) as database:
        database.execute("DROP TABLE accounts")
        database.execute("UPDATE telemetry_raw SET raw_value = '8'")
        database.commit()
    assert "failed" not in in_new_process(again, tmp_path)
    with closing(sqlite3.connect(tmp_path / "wgdss.db")) as database:
        assert database.execute("SELECT raw_value FROM telemetry_raw").fetchall() == [("8",)]
        assert database.execute("SELECT username FROM accounts").fetchall() == []
    assert len(list(copies.glob("wgdss-upgrade-*.zip"))) == 2


@pytest.mark.parametrize("old", [True, False])
def test_an_upgrade_killed_half_way_is_undone_and_done_again(tmp_path, old):
    """As when the service is stopped by force, or the power fails."""

    if old:
        in_new_process(OLD, tmp_path)
    killed = """
import os, sqlite3
from app.server import schema, backup
def die(config, target):
    with sqlite3.connect(backup.database_path()) as db:
        db.execute("CREATE TABLE accounts (half INTEGER)")
        db.execute("DROP TABLE IF EXISTS telemetry_raw")
    os._exit(0)
schema.command.upgrade = die
schema.prepare()
"""
    in_new_process(killed, tmp_path)
    assert (tmp_path / "upgrading.json").exists()
    in_new_process("from app.server import schema; schema.prepare()", tmp_path)
    with closing(sqlite3.connect(tmp_path / "wgdss.db")) as database:
        rows = database.execute("SELECT raw_value FROM telemetry_raw").fetchall()
        assert rows == ([("7",)] if old else [])
        assert database.execute("SELECT username FROM accounts").fetchall() == []
    assert not (tmp_path / "upgrading.json").exists()


# -- starting --------------------------------------------------------------


def test_a_report_gets_through_while_someone_reads_it(data):
    from app.server import startup

    done = threading.Event()

    def read_all_the_time():
        while not done.is_set():
            startup.read()

    readers = [threading.Thread(target=read_all_the_time) for _ in range(3)]
    for reader in readers:
        reader.start()
    try:
        for number in range(100):
            startup.tell(startup.STARTING, str(number))
            wait_for(lambda: (found := startup.read()) and found.problem == str(number), 1)
    finally:
        done.set()
        for reader in readers:
            reader.join()


def test_a_start_is_reported_as_it_went(data, monkeypatch):
    from app.server import startup

    assert startup.wait(first=0) is not None  # no sign of life
    startup.tell(startup.STARTING)
    assert "in time" in startup.wait(first=0, longest=0)
    startup.tell(startup.READY)
    startup.ended()
    assert startup.read().state == startup.STARTING  # the answer is gone with the process
    startup.tell(startup.FAILED, "Port 8080 is taken")
    startup.ended()
    assert startup.wait() == "Port 8080 is taken"
    startup.forget()
    threading.Timer(0.5, startup.tell, [startup.READY]).start()
    assert startup.wait() is None


def test_wgdss_says_when_its_port_is_taken_and_when_it_answers(tmp_path):
    import socket

    with socket.socket() as other, socket.socket() as spare:
        other.bind(("127.0.0.1", 0))
        spare.bind(("127.0.0.1", 0))
        other.listen()
        port, https = other.getsockname()[1], spare.getsockname()[1]
        env = {k: v for k, v in os.environ.items() if k not in ("DATABASE_URL",)}
        env |= {"WGDSS_DATA_DIR": str(tmp_path), "HTTP_PORT": str(port), "HTTPS_PORT": str(https)}
        command = [sys.executable, "-m", "app.server", "serve"]
        done = subprocess.run(command, cwd=BACKEND, env=env, capture_output=True, timeout=90)
        assert done.returncode == 1
        told = json.loads((tmp_path / "startup.json").read_text())
        assert told["state"] == "failed" and str(port) in told["problem"]
    process = subprocess.Popen(
        command, cwd=BACKEND, env={**env, "WGDSS_SUPERVISED": "1"}, stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        wait_for(
            lambda: json.loads((tmp_path / "startup.json").read_text())["state"] == "ready", 60
        )
    finally:
        process.stdin.close()
        assert process.wait(30) == 0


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
    ends = []
    supervisor = Supervisor(child(tmp_path, body), lambda: ends.append(1))
    thread = threading.Thread(target=supervisor.run)
    thread.start()
    wait_for(lambda: (tmp_path / "log").exists() and (tmp_path / "log").read_text() == "xxx")
    supervisor.stop()
    thread.join(20)
    assert not thread.is_alive()
    assert (tmp_path / "log").read_text() == "stopped cleanly"
    assert len(ends) == 3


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


@pytest.mark.skipif(os.name != "nt", reason="About how Windows treats a pipe")
def test_waiting_for_the_supervisor_does_not_freeze_windows():
    """The mathematics library looks at the standard input while it loads, which is
    when training begins. It never finished while a read of that pipe was waiting."""

    script = """
import asyncio, os
os.environ["WGDSS_SUPERVISED"] = "1"
from app.server import run
async def main():
    stop = asyncio.Event()
    run._watch_for_stop(asyncio.get_running_loop(), stop)
    await asyncio.sleep(1)
    import scipy.linalg, scipy.optimize
    print("loaded", stop.is_set(), flush=True)
    await asyncio.wait_for(stop.wait(), 10)
    print("stopped", flush=True)
asyncio.run(main())
"""
    process = subprocess.Popen(
        [sys.executable, "-c", script], cwd=BACKEND, stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, text=True,
    )
    said: list[str] = []
    reader = threading.Thread(target=lambda: said.append(process.stdout.readline()), daemon=True)
    reader.start()
    reader.join(20)
    frozen = reader.is_alive()
    process.stdin.close()  # this also ended the freeze
    reader.join(20)
    rest = process.stdout.read()
    assert not frozen
    assert process.wait(20) == 0
    assert said == ["loaded False\n"] and rest == "stopped\n"


def test_wgdss_stops_without_waiting_for_training(tmp_path):
    script = """
import asyncio, sys, time
from app.server import backup, run
async def long_work():
    await asyncio.to_thread(time.sleep, 60)
backup.keep_backups = long_work
sys.exit(run.serve())
"""
    import socket

    with socket.socket() as one, socket.socket() as two:
        one.bind(("127.0.0.1", 0))
        two.bind(("127.0.0.1", 0))
        ports = {"HTTP_PORT": str(one.getsockname()[1]), "HTTPS_PORT": str(two.getsockname()[1])}
    env = {k: v for k, v in os.environ.items() if k != "DATABASE_URL"}
    process = subprocess.Popen(
        [sys.executable, "-c", script], cwd=BACKEND, stdin=subprocess.PIPE,
        env={**env, **ports, "WGDSS_DATA_DIR": str(tmp_path), "WGDSS_SUPERVISED": "1"},
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    told = tmp_path / "startup.json"
    wait_for(lambda: told.exists() and json.loads(told.read_text())["state"] == "ready", 60)
    process.stdin.close()
    began = time.monotonic()
    assert process.wait(40) == 0
    assert time.monotonic() - began < 15


@pytest.mark.parametrize("mark", [b"", b"\xef\xbb\xbf"])
def test_a_password_can_be_reset_from_powershell(tmp_path, mark):
    in_new_process(
        "from app.server import schema; schema.prepare();"
        "from app.access.accounts import AccountStore;"
        "AccountStore().create_first_admin('boss', 'Boss', 'first password')",
        tmp_path,
    )
    env = {k: v for k, v in os.environ.items() if k != "DATABASE_URL"}
    done = subprocess.run(
        [sys.executable, "-m", "app.server", "reset-password", "boss", "--from-input"],
        cwd=BACKEND, env={**env, "WGDSS_DATA_DIR": str(tmp_path)},
        input=mark + b"second password\r\n", capture_output=True,
    )
    assert done.returncode == 0, done.stderr
    assert "True" in in_new_process(
        "from app.access.accounts import AccountStore;"
        "print(AccountStore().sign_in('boss', 'second password') is not None)",
        tmp_path,
    )
