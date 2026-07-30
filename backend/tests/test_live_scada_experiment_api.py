from __future__ import annotations

import asyncio
import csv
import io
from pathlib import Path
from zipfile import ZipFile

from fastapi import UploadFile

from app.api.live_scada_experiment import upload_session
from app.core.config import settings


HEADERS = [
    "Pen Index",
    "Name",
    "Start Time",
    "End Time",
    "Min Time",
    "Min Value",
    "Max Time",
    "Max Value",
    "Avg Value",
    "Quality",
]


def _source(path: Path) -> Path:
    tags = [
        ("PTL132 GENERATION TOTALS", 1100),
        ("MHO132 TRINIDAD AVERAGE AMBIENT TEMP", 31),
        ("GSYS SYSTEM_CORRECTED_SPIN_TOTAL", 90),
        ("GSYS SYSTEM_AVAIL_TOTAL", 1450),
        ("GSYS SYSTEM_ONLN_TOTAL", 1300),
    ]
    with ZipFile(path, "w") as archive:
        for index, (tag, value) in enumerate(tags):
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(HEADERS)
            writer.writerow(
                [
                    1,
                    tag,
                    "07/23/2026 10:00",
                    "07/23/2026 11:00",
                    "",
                    value,
                    "",
                    value,
                    value,
                    "Good",
                ]
            )
            archive.writestr(f"{index}.csv", output.getvalue())
    return path


def test_upload_endpoint_stages_archives_and_removes_temporary_source(
    tmp_path: Path,
    monkeypatch,
):
    source = _source(tmp_path / "source.zip")
    upload_root = tmp_path / "uploads"
    session_root = tmp_path / "sessions"
    monkeypatch.setattr(settings, "LIVE_SCADA_UPLOAD_ROOT", str(upload_root))
    monkeypatch.setattr(settings, "LIVE_SCADA_SESSION_ROOT", str(session_root))
    monkeypatch.setattr(settings, "LIVE_SCADA_MODEL_ARTIFACT_PATH", "")
    monkeypatch.setattr(
        settings,
        "FROZEN_DEMAND_MODEL_ARTIFACT_PATH",
        str(tmp_path / "missing.joblib"),
    )
    upload = UploadFile(
        filename="operator snapshot.zip",
        file=io.BytesIO(source.read_bytes()),
    )

    session = asyncio.run(
        upload_session(
            file=upload,
            use_weather=False,
            evaluation_mode="LATEST_AS_LIVE",
            holdout_hours=6,
        )
    )

    assert session.source.source_filename == "operator snapshot.zip"
    assert session.weather.requested is False
    assert session.evaluation is not None
    assert session.evaluation.mode == "LATEST_AS_LIVE"
    assert session.artifacts is not None
    assert Path(session.artifacts.source_snapshot_path).is_file()
    assert not list(upload_root.glob("*"))
