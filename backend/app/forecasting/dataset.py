"""One continuous hourly table: demand, temperature and weather."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np

from app.forecasting.holidays import is_holiday
from app.forecasting.weather import COLUMNS, LATEST, POINTS, WeatherStore, hand_set_weights
from app.telemetry.clock import hour_floor, to_local
from app.telemetry.fields import DEMAND, TEMPERATURE
from app.telemetry.store import COLLECTED_SOURCES, TelemetryStore

HOUR = timedelta(hours=1)


@dataclass
class Frame:
    """Hour ``i`` starts at ``start + i`` hours (naive UTC). Missing is NaN."""

    start: datetime
    demand: np.ndarray
    temperature: np.ndarray
    weather: dict[str, np.ndarray]  # {column: [point, hour]}
    weights: dict[str, float]
    # Hours averaged from export windows of up to 79 minutes. Each one already
    # holds some of the hour after it, so it was not really known in time.
    blurred: np.ndarray | None = None

    def __post_init__(self) -> None:
        if self.blurred is None:
            self.blurred = np.zeros(len(self.demand), bool)
        local = [to_local(self.start + index * HOUR) for index in range(len(self.demand))]
        self.hour_of_day = np.array([item.hour for item in local])
        self.weekday = np.array([item.weekday() for item in local])
        self.holiday = np.array([is_holiday(item.date()) for item in local], float)

    def __len__(self) -> int:
        return len(self.demand)

    def before(self, end: int) -> "Frame":
        """The same table without anything from hour ``end`` on."""

        return Frame(
            self.start,
            self.demand[:end],
            self.temperature[:end],
            {name: values[:, :end] for name, values in self.weather.items()},
            self.weights,
            self.blurred[:end],
        )

    def index(self, moment: datetime) -> int:
        return int((moment - self.start).total_seconds() // 3600)

    def hour(self, index: int) -> datetime:
        return self.start + index * HOUR

    def area(self, column: str) -> np.ndarray:
        """Weighted average over the map points, ignoring missing points."""

        values = self.weather[column]
        weights = np.array([self.weights[point.id] for point in POINTS])[:, None]
        present = np.isfinite(values)
        total = (weights * present).sum(0)
        mean = np.divide(
            (weights * np.where(present, values, 0.0)).sum(0),
            total,
            out=np.full(values.shape[1], np.nan),
            where=total > 0,
        )
        mean[total < 0.7] = np.nan
        return mean

    @property
    def has_weather(self) -> np.ndarray:
        return np.isfinite(self.area("temperature_c"))


def load_frame(
    start: datetime,
    end: datetime,
    *,
    telemetry: TelemetryStore,
    weather: WeatherStore,
    lead: str = LATEST,
    weather_since: datetime | None = None,
    weights: dict[str, float] | None = None,
) -> Frame:
    """Load ``[start, end)``."""

    start, end = hour_floor(start), hour_floor(end)
    hours = int((end - start) / HOUR)
    columns, blurred = {}, np.zeros(hours, bool)
    for name in (DEMAND, TEMPERATURE):
        values = np.full(hours, np.nan)
        for row in telemetry.hourly(name, start, end):
            if row.value is not None:
                index = int((row.hour_start - start) / HOUR)
                values[index] = row.value
                if name == DEMAND:
                    blurred[index] = row.source not in COLLECTED_SOURCES
        columns[name] = values
    return Frame(
        start=start,
        demand=columns[DEMAND],
        temperature=columns[TEMPERATURE],
        weather=weather.grid(lead, start, hours, weather_since),
        weights=weights or hand_set_weights(),
        blurred=blurred,
    )


def empty_weather(hours: int) -> dict[str, np.ndarray]:
    return {name: np.full((len(POINTS), hours), np.nan) for name in COLUMNS}
