from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

from sqlalchemy import or_, select

from app.core.config import settings
from app.database.session import SessionLocal
from app.models.scada import ScadaGridSnapshot
from app.services.scada_archive_service import ScadaArchiveService
from app.services.scada_import_service import ScadaImportService
from app.services.scada_snapshot_service import ScadaSnapshotService


@dataclass(frozen=True)
class BatchFileResult:
    filename: str
    status: str
    detail: str
    source_hash: str | None = None


@dataclass(frozen=True)
class ScadaBatchRunResult:
    run_at: str
    mode: str
    input_directory: str
    prior_watermark: str | None
    latest_complete_watermark: str | None
    latest_complete_available_at: str | None
    forecast_issue_time: str | None
    watermark_advanced: bool
    forecast_issued: bool
    forecast_status: str
    forecast_issue: dict[str, object] | None
    files: tuple[BatchFileResult, ...]


@dataclass(frozen=True)
class CompleteSnapshotBoundary:
    observation_time: datetime
    available_at: datetime
    forecast_issue_time: datetime


TRINIDAD_TZ = ZoneInfo("America/Port_of_Spain")


class ScadaBatchIngestionService:
    """Process stable periodic exports; this is not a continuous SCADA stream."""

    def __init__(
        self,
        *,
        session_factory=SessionLocal,
        input_directory: str | Path | None = None,
        state_path: str | Path | None = None,
        stable_seconds: int | None = None,
        clock: Callable[[], datetime] | None = None,
        on_watermark_advanced: Callable[[datetime], object] | None = None,
    ) -> None:
        self.session_factory = session_factory
        self.input_directory = Path(
            input_directory or settings.SCADA_BATCH_INPUT_DIR
        )
        self.state_path = Path(state_path or settings.SCADA_BATCH_STATE_PATH)
        self.stable_seconds = (
            settings.SCADA_BATCH_FILE_STABLE_SECONDS
            if stable_seconds is None
            else stable_seconds
        )
        self.clock = clock or (lambda: datetime.now(TRINIDAD_TZ))
        self.on_watermark_advanced = on_watermark_advanced

    def run(self) -> ScadaBatchRunResult:
        now = self.clock()
        self.input_directory.mkdir(parents=True, exist_ok=True)
        state = self._load_state()
        prior_watermark = _parse_datetime(state.get("watermark"))
        prior_forecast_watermark = _parse_datetime(
            state.get("forecast_watermark")
        )
        processed_hashes = set(state.get("processed_hashes", []))
        results: list[BatchFileResult] = []
        imported_any = False
        for path in sorted(self.input_directory.iterdir(), key=lambda item: item.name):
            if not path.is_file() or path.suffix.lower() not in {".csv", ".zip"}:
                continue
            age = now.timestamp() - path.stat().st_mtime
            if age < self.stable_seconds:
                results.append(
                    BatchFileResult(
                        path.name,
                        "DEFERRED",
                        f"File has not been stable for {self.stable_seconds} seconds",
                    )
                )
                continue
            source_hash = _sha256(path)
            if source_hash in processed_hashes:
                results.append(
                    BatchFileResult(
                        path.name,
                        "UNCHANGED",
                        "Content hash was already processed",
                        source_hash,
                    )
                )
                continue
            try:
                if path.suffix.lower() == ".zip":
                    imported = ScadaArchiveService(
                        session_factory=self.session_factory
                    ).import_archive(path)
                    changed = not imported.skipped_duplicate
                else:
                    imported = ScadaImportService(
                        session_factory=self.session_factory
                    ).import_csv(path)
                    changed = imported.imported
                processed_hashes.add(source_hash)
                imported_any = imported_any or changed
                results.append(
                    BatchFileResult(
                        path.name,
                        "IMPORTED" if changed else "DUPLICATE",
                        "Hash-idempotent import completed",
                        source_hash,
                    )
                )
            except Exception as exc:
                results.append(
                    BatchFileResult(path.name, "FAILED", str(exc), source_hash)
                )

        if imported_any:
            ScadaSnapshotService(
                session_factory=self.session_factory
            ).build_hourly_snapshots(replace_existing=True)
        boundary = self._latest_complete_boundary(now)
        watermark = boundary.observation_time if boundary is not None else None
        advanced = boundary is not None and (
            prior_watermark is None
            or _local_naive(boundary.observation_time) > _local_naive(prior_watermark)
        )
        forecast_due = boundary is not None and (
            prior_forecast_watermark is None
            or _local_naive(boundary.observation_time)
            > _local_naive(prior_forecast_watermark)
        )
        issue_boundary_reached = (
            boundary is not None
            and _local_naive(now) >= boundary.forecast_issue_time
        )
        forecast_issued = False
        forecast_status = "NO_NEW_COMPLETE_DATA"
        forecast_issue: dict[str, object] | None = None
        if (
            forecast_due
            and issue_boundary_reached
            and self.on_watermark_advanced is not None
        ):
            try:
                issued = self.on_watermark_advanced(boundary.forecast_issue_time)
                forecast_status = str(getattr(issued, "status", "READY"))
                forecast_issued = forecast_status == "READY"
                forecast_issue = _issue_payload(issued)
            except Exception as exc:
                forecast_status = "FAILED"
                forecast_issue = {
                    "status": "FAILED",
                    "warnings": [f"Forecast orchestration failed: {exc}"],
                }
        elif forecast_due and not issue_boundary_reached:
            forecast_status = "WAITING_FOR_ISSUE_BOUNDARY"
        elif forecast_due:
            forecast_status = "CALLBACK_NOT_CONFIGURED"
        result = ScadaBatchRunResult(
            run_at=now.isoformat(),
            mode="BATCH_SCADA_EXPORT",
            input_directory=str(self.input_directory),
            prior_watermark=prior_watermark.isoformat() if prior_watermark else None,
            latest_complete_watermark=watermark.isoformat() if watermark else None,
            latest_complete_available_at=(
                boundary.available_at.isoformat() if boundary else None
            ),
            forecast_issue_time=(
                boundary.forecast_issue_time.isoformat() if boundary else None
            ),
            watermark_advanced=advanced,
            forecast_issued=forecast_issued,
            forecast_status=forecast_status,
            forecast_issue=forecast_issue,
            files=tuple(results),
        )
        last_successful = state.get("last_successful_forecast")
        if forecast_issued and forecast_issue is not None:
            last_successful = forecast_issue
            prior_forecast_watermark = watermark
        self._save_state(
            {
                "schema": "wgdss-scada-batch-state-v2",
                "watermark": result.latest_complete_watermark,
                "forecast_watermark": (
                    prior_forecast_watermark.isoformat()
                    if prior_forecast_watermark
                    else None
                ),
                "processed_hashes": sorted(processed_hashes),
                "last_successful_forecast": last_successful,
                "last_run": asdict(result),
            }
        )
        return result

    def _latest_complete_boundary(
        self,
        now: datetime,
    ) -> CompleteSnapshotBoundary | None:
        cutoff = _local_naive(now)
        with self.session_factory() as session:
            snapshot = session.scalar(
                select(ScadaGridSnapshot)
                .where(
                    ScadaGridSnapshot.quality_status.in_(
                        ("GOOD", "USABLE_WITH_WARNING")
                    ),
                    ScadaGridSnapshot.current_demand_mw.is_not(None),
                    ScadaGridSnapshot.temperature_c.is_not(None),
                    ScadaGridSnapshot.spinning_reserve_mw.is_not(None),
                    ScadaGridSnapshot.available_capacity_mw.is_not(None),
                    ScadaGridSnapshot.online_capacity_mw.is_not(None),
                    ScadaGridSnapshot.missing_fields == "",
                    ScadaGridSnapshot.timestamp <= cutoff,
                    or_(
                        ScadaGridSnapshot.available_at.is_(None),
                        ScadaGridSnapshot.available_at <= cutoff,
                    ),
                )
                .order_by(ScadaGridSnapshot.timestamp.desc())
                .limit(1)
            )
        if snapshot is None:
            return None
        available_at = snapshot.available_at or snapshot.timestamp
        local_available = _local_naive(available_at)
        floored = local_available.replace(minute=0, second=0, microsecond=0)
        issue_time = (
            floored
            if local_available == floored
            else floored.replace(minute=0) + _ONE_HOUR
        )
        return CompleteSnapshotBoundary(
            observation_time=_local_naive(snapshot.timestamp),
            available_at=local_available,
            forecast_issue_time=issue_time,
        )

    def _load_state(self) -> dict[str, object]:
        if not self.state_path.is_file():
            return {}
        return json.loads(self.state_path.read_text(encoding="utf-8"))

    def _save_state(self, state: dict[str, object]) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.state_path.with_suffix(self.state_path.suffix + ".tmp")
        temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
        temporary.replace(self.state_path)


def _parse_datetime(value: object) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _local_naive(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(TRINIDAD_TZ).replace(tzinfo=None)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _issue_payload(issue: object) -> dict[str, object]:
    if hasattr(issue, "__dataclass_fields__"):
        return json.loads(
            json.dumps(
                asdict(issue),
                default=lambda value: (
                    value.isoformat() if isinstance(value, datetime) else str(value)
                ),
            )
        )
    return {"status": str(getattr(issue, "status", "READY"))}


_ONE_HOUR = timedelta(hours=1)
