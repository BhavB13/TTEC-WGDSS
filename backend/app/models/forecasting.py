from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

# Every timestamp in this module is naive UTC.


class PointWeather(Base):
    """Forecast weather for one map point, model and hour."""

    __tablename__ = "point_weather"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    point_id: Mapped[str] = mapped_column(String(40), nullable=False)
    model: Mapped[str] = mapped_column(String(32), nullable=False)
    # "day1" was issued about a day ahead (training); "latest" is the newest run.
    lead: Mapped[str] = mapped_column(String(8), nullable=False)
    valid_hour: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    downloaded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    temperature_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    humidity_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    cloud_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    rain_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    sunshine_wm2: Mapped[float | None] = mapped_column(Float, nullable=True)

    __table_args__ = (
        UniqueConstraint("lead", "valid_hour", "model", "point_id", name="uq_point_weather"),
    )


class LoadForecastRun(Base):
    """One issued demand forecast. Kept so history can show what was predicted."""

    __tablename__ = "load_forecast_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    issue_hour: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    data_through: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    weather_used: Mapped[bool] = mapped_column(Boolean, nullable=False)

    points: Mapped[list["LoadForecastPoint"]] = relationship(
        cascade="all, delete-orphan", order_by="LoadForecastPoint.target_hour", lazy="selectin"
    )

    __table_args__ = (Index("idx_load_forecast_runs_issue", "issue_hour"),)


class LoadForecastPoint(Base):
    __tablename__ = "load_forecast_points"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("load_forecast_runs.id", ondelete="CASCADE"), nullable=False
    )
    target_hour: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    horizon_hours: Mapped[int] = mapped_column(Integer, nullable=False)
    expected_mw: Mapped[float] = mapped_column(Float, nullable=False)
    lower_mw: Mapped[float] = mapped_column(Float, nullable=False)
    upper_mw: Mapped[float] = mapped_column(Float, nullable=False)
    # Typical error for this hour; scales the stored error distribution.
    spread_mw: Mapped[float] = mapped_column(Float, nullable=False)

    __table_args__ = (
        UniqueConstraint("run_id", "target_hour", name="uq_load_forecast_point"),
        Index("idx_load_forecast_points_target", "target_hour"),
    )
