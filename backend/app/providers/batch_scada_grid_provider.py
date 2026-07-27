from __future__ import annotations

from datetime import datetime
from typing import Callable
from zoneinfo import ZoneInfo

from sqlalchemy import or_, select

from app.database.session import SessionLocal
from app.models.scada import ScadaGridSnapshot
from app.providers.grid_provider import GridProvider
from app.schemas.grid import (
    GenerationUnitResponse,
    GridStatusResponse,
    TelemetryQuality,
)


TRINIDAD_TZ = ZoneInfo("America/Port_of_Spain")


class BatchScadaGridProvider(GridProvider):
    """Read the latest complete imported SCADA snapshot without control access."""

    def __init__(
        self,
        session_factory=SessionLocal,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.session_factory = session_factory
        self.clock = clock or (lambda: datetime.now(TRINIDAD_TZ))

    async def get_generation_status(self) -> list[GenerationUnitResponse]:
        # The five aggregate trend exports do not contain a verified unit roster.
        return []

    async def get_grid_status(self) -> GridStatusResponse:
        cutoff = _local_naive(self.clock())
        with self.session_factory() as session:
            snapshot = session.scalar(
                select(ScadaGridSnapshot)
                .where(
                    ScadaGridSnapshot.quality_status.in_(
                        ("GOOD", "USABLE_WITH_WARNING")
                    ),
                    ScadaGridSnapshot.current_demand_mw.is_not(None),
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
            raise RuntimeError(
                "No complete, quality-accepted batch SCADA snapshot is available"
            )

        quality = (
            TelemetryQuality.GOOD
            if snapshot.quality_status == "GOOD"
            else TelemetryQuality.UNCERTAIN
        )
        return GridStatusResponse(
            timestamp=snapshot.timestamp,
            received_at=snapshot.available_at or snapshot.timestamp,
            current_demand_mw=float(snapshot.current_demand_mw),
            current_generation_mw=float(snapshot.online_capacity_mw),
            total_available_capacity_mw=float(snapshot.available_capacity_mw),
            reserve_margin_percent=float(snapshot.reserve_margin_percent or 0.0),
            spinning_reserve_mw=float(snapshot.spinning_reserve_mw),
            spinning_reserve_source="GSYS SYSTEM_CORRECTED_SPIN_TOTAL",
            grid_status=(
                "OBSERVED"
                if snapshot.quality_status == "GOOD"
                else "OBSERVED WITH QUALITY WARNING"
            ),
            demand_period=snapshot.timestamp.strftime("%Y-%m-%d %H:00 AST"),
            source_provider="BatchScadaExportProvider",
            generation_units=[],
            quality_status=quality,
            missing_fields=[],
        )


def _local_naive(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(TRINIDAD_TZ).replace(tzinfo=None)
