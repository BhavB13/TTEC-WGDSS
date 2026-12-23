"""Keeps weather, forecasts and the trained model up to date in the background."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.core.config import settings
from app.forecasting.registry import ModelRegistry, NoModel
from app.forecasting.retrain import retrain
from app.forecasting.service import ForecastService, ForecastUnavailable
from app.forecasting.training import NotEnoughHistory
from app.forecasting.weather import WeatherUnavailable, fetch_latest
from app.telemetry.clock import to_local, utc_now

logger = logging.getLogger(__name__)

CHECK_SECONDS = 60
WEATHER_EVERY = timedelta(hours=1)
WEATHER_RETRY = timedelta(minutes=5)
TRAINING_RETRY = timedelta(hours=24)
# Retraining is the heaviest job, so it waits for a quiet hour.
TRAINING_LOCAL_HOUR = 2


@dataclass
class ForecastHealth:
    enabled: bool = False
    forecast_problem: str | None = None
    weather_updated_at: datetime | None = None
    weather_problem: str | None = None
    training_now: bool = False
    training_problem: str | None = None


class ForecastRunner:
    def __init__(
        self,
        service: ForecastService | None = None,
        clock: Callable[[], datetime] = utc_now,
        fetch_weather=fetch_latest,
        train=retrain,
    ) -> None:
        self.service = service or ForecastService(registry=registry)
        self.clock = clock
        self.fetch_weather = fetch_weather
        self.train = train
        self.health = ForecastHealth(enabled=True)
        self._next_weather = datetime.min
        self._next_training = datetime.min
        self._trained_on_simulated: bool | None = None
        self._history_added = False

    def update_weather(self) -> None:
        now = self.clock()
        if now < self._next_weather:
            return
        try:
            self.service.weather.save(self.fetch_weather(), now)
            self.health.weather_updated_at, self.health.weather_problem = now, None
            self._next_weather = now + WEATHER_EVERY
        except WeatherUnavailable as exc:
            self.health.weather_problem = str(exc)
            self._next_weather = now + WEATHER_RETRY

    def issue(self) -> None:
        now = self.clock()
        try:
            self.service.save(self.service.forecast(now), now)
            self.health.forecast_problem = None
        except (ForecastUnavailable, NoModel) as exc:
            self.health.forecast_problem = str(exc)

    def train_soon(self) -> None:
        self._history_added = True

    def training_due(self) -> bool:
        if self._history_added:
            return True
        now = self.clock()
        # Waiting makes sense after a failure, not after the data changed kind.
        same_kind = self._trained_on_simulated in (None, self.service.simulated)
        if now < self._next_training and same_kind:
            return False
        newest = self.service.registry.newest()
        try:
            self.service.model()
        except NoModel:
            return True  # nothing to forecast with yet
        if newest is None:
            return True
        due = now - newest >= timedelta(days=settings.FORECAST_RETRAIN_DAYS)
        return due and to_local(now).hour == TRAINING_LOCAL_HOUR

    def train_now(self) -> None:
        self.health.training_now = True
        self._history_added = False
        self._trained_on_simulated = self.service.simulated
        try:
            result = self.train(
                self.service.telemetry, self.service.weather, self.service.registry, self.clock()
            )
            self.health.training_problem = None
            logger.info(
                "Forecast model %s trained, %s",
                result["version"],
                "now in use" if result["promoted"] else "kept in reserve",
            )
        except (NotEnoughHistory, NoModel) as exc:
            self.health.training_problem = str(exc)
        finally:
            self.health.training_now = False
            self._next_training = self.clock() + TRAINING_RETRY

    async def _repeat(self, step: Callable[[], None]) -> None:
        while True:
            try:
                await asyncio.to_thread(step)
            except Exception:  # one bad cycle must not stop forecasting
                logger.exception("Forecast task failed")
            await asyncio.sleep(CHECK_SECONDS)

    def _forecast_step(self) -> None:
        self.update_weather()
        self.issue()

    def _training_step(self) -> None:
        if self.training_due():
            self.train_now()

    async def run(self) -> None:
        # Separate loops: forecasts continue while a model is being trained.
        await asyncio.gather(self._repeat(self._forecast_step), self._repeat(self._training_step))


def history_added() -> None:
    """Train soon: more history may be what a first or better model needs."""

    if _runner is not None:
        _runner.train_soon()


registry = ModelRegistry()
_runner: ForecastRunner | None = None


def start_forecasting() -> asyncio.Task:
    """Runs without SCADA too, so that imported history can be learned from first."""

    global _runner
    _runner = ForecastRunner()
    return asyncio.create_task(_runner.run(), name="demand-forecast")


def forecast_health() -> ForecastHealth:
    return _runner.health if _runner is not None else ForecastHealth()
