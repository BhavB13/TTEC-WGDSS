from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.models.scada import ScadaGridSnapshot
from app.providers.batch_scada_grid_provider import BatchScadaGridProvider


@pytest.mark.asyncio
async def test_batch_provider_returns_latest_complete_as_of_snapshot(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'batch-provider.db'}")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    with session_factory() as session:
        session.add_all(
            [
                _snapshot(
                    timestamp=datetime(2026, 7, 23, 9),
                    available_at=datetime(2026, 7, 23, 9, 17),
                    demand=1100.0,
                    tra=1280.0,
                ),
                _snapshot(
                    timestamp=datetime(2026, 7, 23, 10),
                    available_at=datetime(2026, 7, 23, 10, 17),
                    demand=1110.0,
                    tra=1290.0,
                ),
                _snapshot(
                    timestamp=datetime(2026, 7, 23, 11),
                    available_at=datetime(2026, 7, 23, 11, 17),
                    demand=9999.0,
                    tra=9999.0,
                ),
            ]
        )
        session.commit()

    provider = BatchScadaGridProvider(
        session_factory=session_factory,
        clock=lambda: datetime(2026, 7, 23, 10, 30),
    )
    status = await provider.get_grid_status()

    assert status.timestamp == datetime(2026, 7, 23, 10)
    assert status.received_at == datetime(2026, 7, 23, 10, 17)
    assert status.current_demand_mw == 1110.0
    assert status.current_generation_mw == 1290.0
    assert status.spinning_reserve_mw == 95.0
    assert status.source_provider == "BatchScadaExportProvider"
    assert await provider.get_generation_status() == []


@pytest.mark.asyncio
async def test_batch_provider_fails_closed_without_complete_snapshot(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'batch-missing.db'}")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    with session_factory() as session:
        row = _snapshot(
            timestamp=datetime(2026, 7, 23, 10),
            available_at=datetime(2026, 7, 23, 10, 17),
            demand=1110.0,
            tra=1290.0,
        )
        row.missing_fields = "temperature_c"
        session.add(row)
        session.commit()

    provider = BatchScadaGridProvider(
        session_factory=session_factory,
        clock=lambda: datetime(2026, 7, 23, 10, 30),
    )

    with pytest.raises(RuntimeError, match="No complete"):
        await provider.get_grid_status()


def _snapshot(
    *,
    timestamp: datetime,
    available_at: datetime,
    demand: float,
    tra: float,
) -> ScadaGridSnapshot:
    return ScadaGridSnapshot(
        timestamp=timestamp,
        available_at=available_at,
        current_demand_mw=demand,
        temperature_c=29.0,
        spinning_reserve_mw=95.0,
        available_capacity_mw=1400.0,
        online_capacity_mw=tra,
        reserve_margin_mw=1400.0 - demand,
        reserve_margin_percent=(1400.0 - demand) / demand * 100.0,
        online_spare_mw=tra - demand,
        quality_status="GOOD",
        missing_fields="",
        coverage_percent=100.0,
        source="batch.csv",
    )
