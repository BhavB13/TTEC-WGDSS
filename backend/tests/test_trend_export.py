import io
from datetime import datetime, timedelta
from zipfile import ZipFile

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.telemetry.fields import DEMAND, SPIN, tag_map
from app.telemetry.store import TelemetryStore
from app.telemetry.trend_export import NotAnExport, hourly_means, import_export, parse

HEADER = "Pen Index,Name,Start Time,End Time,Min Time,Min Value,Max Time,Max Value,Avg Value,Quality"
T0 = datetime(2026, 6, 1, 0, 0)  # Trinidad time


def row(start, minutes, value, tag=DEMAND, quality="Good", layout="%m/%d/%Y %H:%M:%S"):
    end = start + timedelta(minutes=minutes)
    name = tag_map().get(tag, tag)
    return f"1,{name},{start.strftime(layout)},{end.strftime(layout)},,,,,{value},{quality}"


def export(*rows, encoding="utf-8"):
    return "\r\n".join([HEADER, *rows]).encode(encoding)


@pytest.fixture
def store(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 't.db'}")
    Base.metadata.create_all(engine)
    return TelemetryStore(sessionmaker(bind=engine, expire_on_commit=False))


def test_windows_that_cross_the_hour_are_shared_by_overlap():
    utc = datetime(2026, 6, 1, 4)
    windows = {
        (utc - timedelta(minutes=30), utc + timedelta(minutes=30), 1000.0),
        (utc + timedelta(minutes=30), utc + timedelta(minutes=90), 1100.0),
    }
    # Only the middle hour is covered: half by each window.
    assert hourly_means(windows) == {utc: 1050.0}


def test_a_stretch_exported_twice_counts_once():
    utc = datetime(2026, 6, 1, 4)
    half = utc + timedelta(minutes=30)
    windows = {(utc, utc + timedelta(hours=1), 1000.0), (utc, half, 1200.0)}
    # First half: the mean of both. Second half: the only one.
    assert hourly_means(windows) == {utc: 1050.0}


def test_overlapping_windows_do_not_fake_coverage():
    utc = datetime(2026, 6, 1, 4)
    twice = {(utc, utc + timedelta(minutes=30), 1.0), (utc, utc + timedelta(minutes=30), 2.0)}
    assert hourly_means(twice) == {}


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16"])
def test_import_writes_utc_hours_and_explains_what_it_skipped(store, encoding):
    rows = [row(T0 + timedelta(hours=h), 60, 1000 + h) for h in range(5)]
    rows += [
        row(T0, 60, 1000),  # the same row twice
        row(T0 + timedelta(hours=5), 60, 900, quality="Bad"),
        row(T0, 60, 5, tag="SOMETHING ELSE"),
        row(T0 + timedelta(hours=6), 60, "n/a"),
        row(T0, 60, 80, tag=SPIN),
    ]
    done = import_export("june.csv", export(*rows, encoding=encoding), store)
    assert done.hours_added == {DEMAND: 5, SPIN: 1}
    assert done.first_hour == datetime(2026, 6, 1, 4)
    assert len(done.notes) == 3 and "1 rows skipped not marked good" in done.notes
    assert store.hourly(DEMAND, T0, T0 + timedelta(days=1))[0].value == 1000


@pytest.mark.parametrize("layout", ["%m/%d/%Y %I:%M:%S %p", "%Y-%m-%d %H:%M", "%m/%d/%y %H:%M"])
def test_date_layouts(layout):
    parsed = parse("a.csv", export(row(T0, 60, 1000, layout=layout)))
    assert parsed.windows[DEMAND] == {
        (datetime(2026, 6, 1, 4), datetime(2026, 6, 1, 5), 1000.0)
    }


def test_a_zip_of_exports(store):
    box = io.BytesIO()
    with ZipFile(box, "w") as archive:
        archive.writestr("a/one.csv", export(row(T0, 60, 1000)))
        archive.writestr("a/two.csv", export(row(T0 + timedelta(hours=1), 60, 1001)))
        archive.writestr("readme.txt", "hello")
    done = import_export("all.zip", box.getvalue(), store)
    assert (done.files, done.hours_added) == (2, {DEMAND: 2})


@pytest.mark.parametrize(
    "content, words",
    [
        (b"PK\x03\x04broken", "damaged"),
        (b"a,b\n1,2\n", "no column"),
        (b"", "no column"),
        (b"\x00\x81\x8d\xff", "not text|no column|not a readable"),
        (export(row(T0, 20, 1000)), "No usable"),
    ],
)
def test_unusable_files_are_refused_in_plain_words(store, content, words):
    with pytest.raises(NotAnExport, match=words):
        import_export("x", content, store)
