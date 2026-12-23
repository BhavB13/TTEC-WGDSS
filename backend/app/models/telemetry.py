from datetime import datetime

from sqlalchemy import DateTime, Float, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

# Every timestamp in this module is naive UTC.


class TelemetryRaw(Base):
    """Readings exactly as received. Rows are only ever added."""

    __tablename__ = "telemetry_raw"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    field: Mapped[str] = mapped_column(String(40), nullable=False)
    tag: Mapped[str] = mapped_column(String(255), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    value: Mapped[float | None] = mapped_column(Float, nullable=True)
    raw_value: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    raw_quality: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    unit: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="scada_api")

    __table_args__ = (
        # Not unique: a source may revise a reading, even back to an old value.
        Index("idx_telemetry_raw_tag_time", "source", "tag", "observed_at"),
        Index("idx_telemetry_raw_field_time", "field", "observed_at"),
    )


class TelemetryClean(Base):
    """One judged reading per field and time, with the reasons for the judgement."""

    __tablename__ = "telemetry_clean"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    field: Mapped[str] = mapped_column(String(40), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    # When this judgement became possible, which can be after the reading itself.
    known_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    value: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    flags: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    raw_id: Mapped[int] = mapped_column(Integer, nullable=False)

    __table_args__ = (
        UniqueConstraint("field", "observed_at", name="uq_telemetry_clean_field_time"),
    )


class TelemetryHourly(Base):
    """Time-weighted hourly means. ``value`` is empty when coverage is too low."""

    __tablename__ = "telemetry_hourly"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    field: Mapped[str] = mapped_column(String(40), nullable=False)
    hour_start: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    value: Mapped[float | None] = mapped_column(Float, nullable=True)
    coverage: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    filled_minutes: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    sample_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    available_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    __table_args__ = (
        UniqueConstraint("field", "hour_start", name="uq_telemetry_hourly_field_hour"),
    )


class TelemetryCollectorState(Base):
    """Collector progress per field, so a restart resumes where it stopped."""

    __tablename__ = "telemetry_collector_state"

    field: Mapped[str] = mapped_column(String(40), primary_key=True)
    searched_through: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_rescan_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
