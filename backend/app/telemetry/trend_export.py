"""Read original SCADA trend exports (CSV, or a ZIP of them) into hourly means.

Each row is an average over a window that rarely lines up with the clock hour, so
an hour is the mean of the windows that overlap it, weighted by the overlap.
"""

from __future__ import annotations

import csv
import io
import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from itertools import pairwise
from zipfile import BadZipFile, ZipFile

from app.telemetry.clock import TRINIDAD_TZ, hour_floor, to_utc_naive
from app.telemetry.fields import tag_map
from app.telemetry.store import TelemetryStore

COLUMNS = ("name", "start time", "end time", "avg value", "quality")
# "Other" is common in the 2025-2026 exports and was accepted there too.
USABLE_QUALITY = {"good", "other"}
MAX_WINDOW = timedelta(hours=2)
MIN_COVERAGE = 0.9
MAX_FILES = 500
MAX_FILE_BYTES = 100_000_000
MAX_TOTAL_BYTES = 500_000_000
# Exports write the month first. Day-first is tried only when that is impossible.
_FORMATS = tuple(
    f"{day} {time}"
    for day in ("%m/%d/%Y", "%m/%d/%y", "%d/%m/%Y")
    for time in ("%H:%M:%S", "%H:%M", "%I:%M:%S %p", "%I:%M %p")
)


class NotAnExport(ValueError):
    """The message is safe to show to an engineer."""


@dataclass
class Parsed:
    files: int = 0
    windows: dict[str, set[tuple[datetime, datetime, float]]] = field(
        default_factory=lambda: defaultdict(set)
    )
    skipped: Counter = field(default_factory=Counter)


def parse(name: str, content: bytes) -> Parsed:
    parsed = Parsed()
    if content[:4] != b"PK\x03\x04":
        _read_csv(name, content, parsed)
        return parsed
    try:
        with ZipFile(io.BytesIO(content)) as archive:
            members = [
                item for item in archive.infolist() if item.filename.lower().endswith(".csv")
            ]
            if not members:
                raise NotAnExport("The ZIP has no CSV files in it")
            if len(members) > MAX_FILES:
                raise NotAnExport(f"The ZIP has more than {MAX_FILES} files")
            total = 0
            for item in members:
                # The size written in a ZIP can be wrong, so count what is read.
                with archive.open(item) as handle:
                    data = handle.read(MAX_FILE_BYTES + 1)
                total += len(data)
                if len(data) > MAX_FILE_BYTES or total > MAX_TOTAL_BYTES:
                    raise NotAnExport("The files in the ZIP are too large")
                _read_csv(item.filename, data, parsed)
    except (BadZipFile, RuntimeError, NotImplementedError) as exc:
        raise NotAnExport("The ZIP is damaged or has a password") from exc
    return parsed


def _read_csv(name: str, content: bytes, parsed: Parsed) -> None:
    name = name.replace("\\", "/").rsplit("/", 1)[-1]
    reader = csv.DictReader(io.StringIO(_decode(content), newline=""))
    headers = {
        " ".join(item.lower().replace("_", " ").split()): item
        for item in reader.fieldnames or ()
        if item
    }
    missing = [item for item in COLUMNS if item not in headers]
    if missing:
        raise NotAnExport(f"{name} has no column named {missing[0]!r}")
    fields = {tag.strip().casefold(): key for key, tag in tag_map().items()}
    parsed.files += 1
    try:
        for row in reader:
            text = {key: (row.get(headers[key]) or "").strip() for key in COLUMNS}
            if not any(text.values()):
                continue
            target = fields.get(text["name"].casefold())
            if target is None:
                parsed.skipped["for tags WGDSS does not use"] += 1
                continue
            if text["quality"].lower() not in USABLE_QUALITY:
                parsed.skipped["not marked good"] += 1
                continue
            try:
                start, end = _time(text["start time"]), _time(text["end time"])
                value = float(text["avg value"])
            except ValueError:
                parsed.skipped["with a time or value that cannot be read"] += 1
                continue
            if not math.isfinite(value) or not timedelta() < end - start <= MAX_WINDOW:
                parsed.skipped["with a time or value that cannot be read"] += 1
                continue
            parsed.windows[target].add((start, end, value))
    except csv.Error as exc:
        raise NotAnExport(f"{name} is not a readable CSV file") from exc


def _decode(content: bytes) -> str:
    encodings = ("utf-16",) if content[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1252")
    for encoding in encodings:
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise NotAnExport("The file is not text")


def _time(text: str) -> datetime:
    text = " ".join(text.split())
    try:
        moment = datetime(1899, 12, 30) + timedelta(days=float(text))  # an Excel date
    except (ValueError, OverflowError):
        try:
            moment = datetime.fromisoformat(text)
        except ValueError:
            for layout in _FORMATS:
                try:
                    moment = datetime.strptime(text, layout)
                    break
                except ValueError:
                    continue
            else:
                raise
    return to_utc_naive(moment, TRINIDAD_TZ)


def hourly_means(windows: set[tuple[datetime, datetime, float]]) -> dict[datetime, float]:
    parts: dict[datetime, list[tuple[datetime, datetime, float]]] = defaultdict(list)
    for start, end, value in windows:
        hour = hour_floor(start)
        while hour < end:
            begin, finish = max(start, hour), min(end, hour + timedelta(hours=1))
            if finish > begin:
                parts[hour].append((begin, finish, value))
            hour += timedelta(hours=1)
    result = {}
    for hour, pieces in parts.items():
        # Between any two edges the same windows apply. Where several overlap their
        # mean is used, so a stretch exported twice does not count twice.
        edges = sorted({edge for begin, finish, _ in pieces for edge in (begin, finish)})
        covered = total = 0.0
        for left, right in pairwise(edges):
            values = [value for begin, finish, value in pieces if begin <= left and finish >= right]
            if values:
                seconds = (right - left).total_seconds()
                covered += seconds
                total += seconds * sum(values) / len(values)
        if covered / 3600 >= MIN_COVERAGE:
            result[hour] = total / covered
    return result


@dataclass(frozen=True)
class Imported:
    files: int
    first_hour: datetime
    last_hour: datetime
    hours_added: dict[str, int]
    notes: list[str]


def import_export(name: str, content: bytes, store: TelemetryStore) -> Imported:
    parsed = parse(name, content)
    hours = {key: hourly_means(windows) for key, windows in parsed.windows.items()}
    covered = [hour for values in hours.values() for hour in values]
    if not covered:
        raise NotAnExport("No usable SCADA readings were found in this file")
    added = {
        # Windows run up to 79 minutes, so an hour is complete about an hour late.
        key: store.import_hours(key, values, "trend_export", timedelta(hours=1))
        for key, values in hours.items()
    }
    return Imported(
        files=parsed.files,
        first_hour=min(covered),
        last_hour=max(covered),
        hours_added=added,
        notes=[f"{count:,} rows skipped {reason}" for reason, count in parsed.skipped.items()],
    )
