from __future__ import annotations

from app.providers.grid_provider import GridProvider
from app.schemas.grid import GenerationUnitResponse, GridStatusResponse, TelemetryQuality
from app.telemetry.clock import to_local, utc_now
from app.telemetry.fields import AVAILABLE, DEMAND, REQUIRED_LIVE_FIELDS, SPIN
from app.telemetry.state import DataState, telemetry_state
from app.telemetry.store import TelemetryStore


class ScadaApiGridProvider(GridProvider):
    """Latest collected SCADA readings. Fails closed when they are too old."""

    def __init__(self, store: TelemetryStore | None = None, clock=utc_now) -> None:
        self.store = store or TelemetryStore()
        self.clock = clock

    async def get_generation_status(self) -> list[GenerationUnitResponse]:
        # The five system totals carry no verified list of units.
        return []

    async def get_grid_status(self) -> GridStatusResponse:
        current = telemetry_state(self.store, self.clock(), self.store.config)
        old = [
            name
            for name in REQUIRED_LIVE_FIELDS
            if current.fields[name].state is DataState.REPLAY
        ]
        if old:
            raise RuntimeError("No recent SCADA reading for: " + ", ".join(old))
        fields = current.fields
        demand, available = fields[DEMAND].value, fields[AVAILABLE].value
        oldest = min(fields[name].observed_at for name in REQUIRED_LIVE_FIELDS)
        if current.state is DataState.DELAYED:
            quality = TelemetryQuality.STALE
        elif any(fields[name].quality == "UNCERTAIN" for name in REQUIRED_LIVE_FIELDS):
            quality = TelemetryQuality.UNCERTAIN
        else:
            quality = TelemetryQuality.GOOD
        return GridStatusResponse(
            timestamp=to_local(oldest),
            received_at=to_local(current.as_of),
            current_demand_mw=demand,
            # The demand tag is itself the system generation total.
            current_generation_mw=demand,
            total_available_capacity_mw=available,
            reserve_margin_percent=(available - demand) / demand * 100 if demand else 0.0,
            spinning_reserve_mw=fields[SPIN].value,
            spinning_reserve_source="GSYS SYSTEM_CORRECTED_SPIN_TOTAL",
            grid_status="OBSERVED" if quality is TelemetryQuality.GOOD else "OBSERVED WITH WARNING",
            demand_period=to_local(oldest).strftime("%Y-%m-%d %H:%M AST"),
            # The dashboard treats every "Mock" source as a simulation.
            source_provider="MockScadaApiSimulator" if current.simulated else "ScadaApiGridProvider",
            quality_status=quality,
        )
