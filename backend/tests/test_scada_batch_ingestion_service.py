import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.models.scada import ScadaGridSnapshot
from app.services.scada_batch_ingestion_service import (
    CompleteSnapshotBoundary,
    ScadaBatchIngestionService,
)


def test_batch_defers_changing_file(monkeypatch, tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    source = inbox / "latest.csv"
    source.write_text("still changing", encoding="utf-8")
    now = datetime.now(timezone.utc)

    service = ScadaBatchIngestionService(
        input_directory=inbox,
        state_path=tmp_path / "state.json",
        stable_seconds=60,
        clock=lambda: now,
    )
    monkeypatch.setattr(service, "_latest_complete_boundary", lambda _now: None)

    result = service.run()

    assert result.files[0].status == "DEFERRED"
    assert result.mode == "BATCH_SCADA_EXPORT"
    assert result.forecast_issued is False


def test_batch_processes_stable_file_once_and_advances_once(monkeypatch, tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    source = inbox / "latest.csv"
    source.write_text("stable", encoding="utf-8")
    now = datetime.now(timezone.utc)
    old = (now - timedelta(minutes=5)).timestamp()
    os.utime(source, (old, old))
    imported = []
    issued = []

    class FakeImporter:
        def __init__(self, session_factory):
            pass

        def import_csv(self, path):
            imported.append(path.name)
            return SimpleNamespace(imported=True)

    class FakeSnapshots:
        def __init__(self, session_factory):
            pass

        def build_hourly_snapshots(self, replace_existing):
            return None

    monkeypatch.setattr(
        "app.services.scada_batch_ingestion_service.ScadaImportService",
        FakeImporter,
    )
    monkeypatch.setattr(
        "app.services.scada_batch_ingestion_service.ScadaSnapshotService",
        FakeSnapshots,
    )
    service = ScadaBatchIngestionService(
        input_directory=inbox,
        state_path=tmp_path / "state.json",
        stable_seconds=60,
        clock=lambda: now,
        on_watermark_advanced=issued.append,
    )
    watermark = datetime(2026, 7, 23, 12)
    issue_time = datetime(2026, 7, 23, 13)
    monkeypatch.setattr(
        service,
        "_latest_complete_boundary",
        lambda _now: CompleteSnapshotBoundary(
            observation_time=watermark,
            available_at=watermark + timedelta(minutes=17),
            forecast_issue_time=issue_time,
        ),
    )

    first = service.run()
    second = service.run()

    assert imported == ["latest.csv"]
    assert first.watermark_advanced is True
    assert first.forecast_issued is True
    assert second.watermark_advanced is False
    assert second.forecast_issued is False
    assert issued == [issue_time]
    assert first.latest_complete_available_at == "2026-07-23T12:17:00"
    assert first.forecast_issue_time == "2026-07-23T13:00:00"
    assert second.files[0].status == "UNCHANGED"


def test_batch_does_not_claim_forecast_when_orchestrator_fails_closed(
    monkeypatch,
    tmp_path,
):
    service = ScadaBatchIngestionService(
        input_directory=tmp_path / "inbox",
        state_path=tmp_path / "state.json",
        stable_seconds=0,
        on_watermark_advanced=lambda _watermark: SimpleNamespace(
            status="UNAVAILABLE"
        ),
    )
    watermark = datetime(2026, 7, 23, 12)
    monkeypatch.setattr(
        service,
        "_latest_complete_boundary",
        lambda _now: CompleteSnapshotBoundary(
            observation_time=watermark,
            available_at=watermark + timedelta(minutes=17),
            forecast_issue_time=watermark + timedelta(hours=1),
        ),
    )

    result = service.run()

    assert result.watermark_advanced is True
    assert result.forecast_issued is False
    assert result.forecast_status == "UNAVAILABLE"


def test_batch_retries_same_watermark_until_forecast_succeeds(
    monkeypatch,
    tmp_path,
):
    statuses = iter(("UNAVAILABLE", "READY"))
    issued: list[datetime] = []

    def callback(issue_time):
        issued.append(issue_time)
        return SimpleNamespace(status=next(statuses))

    service = ScadaBatchIngestionService(
        input_directory=tmp_path / "inbox",
        state_path=tmp_path / "state.json",
        stable_seconds=0,
        on_watermark_advanced=callback,
    )
    watermark = datetime(2026, 7, 23, 12)
    issue_time = datetime(2026, 7, 23, 13)
    monkeypatch.setattr(
        service,
        "_latest_complete_boundary",
        lambda _now: CompleteSnapshotBoundary(
            observation_time=watermark,
            available_at=watermark + timedelta(minutes=17),
            forecast_issue_time=issue_time,
        ),
    )

    failed = service.run()
    retried = service.run()
    settled = service.run()

    assert failed.watermark_advanced is True
    assert failed.forecast_issued is False
    assert retried.watermark_advanced is False
    assert retried.forecast_issued is True
    assert settled.forecast_issued is False
    assert issued == [issue_time, issue_time]


def test_batch_waits_until_aligned_issue_time_before_inference(
    monkeypatch,
    tmp_path,
):
    current = [datetime(2026, 7, 23, 12, 20)]
    issued: list[datetime] = []
    service = ScadaBatchIngestionService(
        input_directory=tmp_path / "inbox",
        state_path=tmp_path / "state.json",
        stable_seconds=0,
        clock=lambda: current[0],
        on_watermark_advanced=lambda issue_time: (
            issued.append(issue_time)
            or SimpleNamespace(status="READY")
        ),
    )
    boundary = CompleteSnapshotBoundary(
        observation_time=datetime(2026, 7, 23, 12),
        available_at=datetime(2026, 7, 23, 12, 17),
        forecast_issue_time=datetime(2026, 7, 23, 13),
    )
    monkeypatch.setattr(
        service,
        "_latest_complete_boundary",
        lambda _now: boundary,
    )

    waiting = service.run()
    current[0] = datetime(2026, 7, 23, 13)
    issued_result = service.run()

    assert waiting.watermark_advanced is True
    assert waiting.forecast_status == "WAITING_FOR_ISSUE_BOUNDARY"
    assert waiting.forecast_issued is False
    assert issued == [datetime(2026, 7, 23, 13)]
    assert issued_result.watermark_advanced is False
    assert issued_result.forecast_issued is True


def test_batch_deduplicates_renamed_files_by_content_hash(monkeypatch, tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    first = inbox / "a.csv"
    second = inbox / "b.csv"
    first.write_text("identical payload", encoding="utf-8")
    second.write_text("identical payload", encoding="utf-8")
    now = datetime.now(timezone.utc)
    old = (now - timedelta(minutes=5)).timestamp()
    os.utime(first, (old, old))
    os.utime(second, (old, old))
    imported: list[str] = []

    class FakeImporter:
        def __init__(self, session_factory):
            pass

        def import_csv(self, path):
            imported.append(path.name)
            return SimpleNamespace(imported=True)

    class FakeSnapshots:
        def __init__(self, session_factory):
            pass

        def build_hourly_snapshots(self, replace_existing):
            return None

    monkeypatch.setattr(
        "app.services.scada_batch_ingestion_service.ScadaImportService",
        FakeImporter,
    )
    monkeypatch.setattr(
        "app.services.scada_batch_ingestion_service.ScadaSnapshotService",
        FakeSnapshots,
    )
    service = ScadaBatchIngestionService(
        input_directory=inbox,
        state_path=tmp_path / "state.json",
        stable_seconds=0,
        clock=lambda: now,
    )
    monkeypatch.setattr(service, "_latest_complete_boundary", lambda _now: None)

    result = service.run()

    assert imported == ["a.csv"]
    assert [item.status for item in result.files] == ["IMPORTED", "UNCHANGED"]
    assert result.files[0].source_hash == result.files[1].source_hash


def test_future_complete_snapshot_cannot_advance_batch_watermark(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'batch.db'}")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    now = datetime(2026, 7, 23, 14, tzinfo=timezone.utc)
    with session_factory() as session:
        session.add_all(
            [
                _snapshot(datetime(2026, 7, 23, 9), datetime(2026, 7, 23, 10)),
                _snapshot(datetime(2026, 7, 24, 9), datetime(2026, 7, 24, 10)),
            ]
        )
        session.commit()
    service = ScadaBatchIngestionService(
        session_factory=session_factory,
        input_directory=tmp_path / "inbox",
        state_path=tmp_path / "state.json",
        clock=lambda: now,
    )

    boundary = service._latest_complete_boundary(now)

    assert boundary is not None
    assert boundary.observation_time == datetime(2026, 7, 23, 9)
    assert boundary.forecast_issue_time == datetime(2026, 7, 23, 10)


def _snapshot(timestamp: datetime, available_at: datetime) -> ScadaGridSnapshot:
    return ScadaGridSnapshot(
        timestamp=timestamp,
        available_at=available_at,
        current_demand_mw=1000.0,
        temperature_c=29.0,
        spinning_reserve_mw=100.0,
        available_capacity_mw=1400.0,
        online_capacity_mw=1250.0,
        reserve_margin_mw=400.0,
        reserve_margin_percent=40.0,
        online_spare_mw=250.0,
        quality_status="GOOD",
        missing_fields="",
        coverage_percent=100.0,
        source="batch.csv",
    )
