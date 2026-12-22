"""Advisory generation plans: which capacity to start, when, and what it does to risk.

Nothing here can control plant. A plan is a shared note with arithmetic.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import product

import numpy as np
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.database.session import SessionLocal
from app.forecasting.model import LEVELS, Uncertainty
from app.forecasting.service import Forecast
from app.models.operations import SavedPlan

HOUR = timedelta(hours=1)
# Keeps the search small whatever is configured.
MAX_COMBINATIONS = 5000


class InvalidPlan(ValueError):
    """The message is written for control engineers."""


class PlanChanged(RuntimeError):
    pass


@dataclass(frozen=True)
class Block:
    id: str
    label: str
    unit_mw: float
    available_units: int
    lead_minutes: int
    # False until T&TEC confirms the figures.
    confirmed: bool


@dataclass(frozen=True)
class Action:
    block_id: str
    units: int
    start_at: datetime  # naive UTC


@dataclass(frozen=True)
class PlannedAction:
    action: Action
    label: str
    total_mw: float
    online_at: datetime
    # PLANNED, STARTING (should be on its way) or CHECK (should already be online).
    status: str
    counted: bool


@dataclass(frozen=True)
class PlanHour:
    target_hour: datetime
    expected_mw: float
    capacity_mw: float
    margin_mw: float
    chance_short_percent: float
    level: str


@dataclass(frozen=True)
class Evaluation:
    actions: tuple[PlannedAction, ...]
    hours: tuple[PlanHour, ...]
    highest_chance_percent: float
    # Extra capacity still needed to bring every hour below the watch level.
    short_by_mw: float
    problems: tuple[str, ...]


@dataclass(frozen=True)
class Situation:
    """Everything a plan is judged against."""

    now: datetime
    forecast: Forecast
    uncertainty: dict[int, Uncertainty]  # by gap
    online_mw: float
    online_observed_at: datetime
    available_mw: float | None
    reserve_mw: float

    def chances(self, capacity: np.ndarray) -> np.ndarray:
        """Chance, per forecast hour, that demand eats into the reserve."""

        return np.array(
            [
                self.uncertainty[p.gap].chance_above(p.expected_mw, p.spread_mw, c - self.reserve_mw)
                for p, c in zip(self.forecast.points, capacity, strict=True)
            ]
        )

    def needed(self, chance: float) -> np.ndarray:
        """Capacity that keeps each hour's chance at or below ``chance``."""

        return np.array(
            [
                p.expected_mw
                + p.spread_mw * float(np.interp(1 - chance, LEVELS, self.uncertainty[p.gap].quantiles))
                + self.reserve_mw
                for p in self.forecast.points
            ]
        )


def risk_level(chance: float) -> str:
    for level, threshold in (
        ("ACT", settings.CAPACITY_RISK_ADD_GENERATION_PROBABILITY_THRESHOLD),
        ("PREPARE", settings.CAPACITY_RISK_PREPARE_PROBABILITY_THRESHOLD),
        ("WATCH", settings.CAPACITY_RISK_WATCH_PROBABILITY_THRESHOLD),
    ):
        if chance >= threshold:
            return level
    return "NORMAL"


def blocks() -> tuple[Block, ...]:
    found = []
    if settings.CAPACITY_PLAN_SMALL_BLOCK_CAPACITY_MW > 0:
        found.append(
            Block(
                settings.CAPACITY_PLAN_SMALL_BLOCK_ID,
                settings.CAPACITY_PLAN_SMALL_BLOCK_LABEL,
                settings.CAPACITY_PLAN_SMALL_BLOCK_CAPACITY_MW,
                max(0, settings.CAPACITY_PLAN_SMALL_STARTABLE_COUNT),
                settings.CAPACITY_PLAN_SMALL_STARTUP_LEAD_MINUTES,
                settings.CAPACITY_PLAN_SMALL_VERIFICATION_STATUS.upper() == "CONFIRMED",
            )
        )
    heavy = [float(x) for x in settings.CAPACITY_PLAN_HEAVY_BLOCKS_MW.split(",") if x.strip()]
    for index, size in enumerate(heavy, start=1):
        if size > 0:
            found.append(
                Block(
                    f"heavy-start-{index}",
                    f"Heavy start {index}",
                    size,
                    1,
                    settings.CAPACITY_PLAN_HEAVY_STARTUP_LEAD_MINUTES,
                    settings.CAPACITY_PLAN_HEAVY_VERIFICATION_STATUS.upper() == "CONFIRMED",
                )
            )
    return tuple(found)


def check(actions: list[Action], now: datetime, already_shared: frozenset = frozenset()) -> None:
    """Refuse a plan that could never be carried out.

    A start that is already in the shared plan may stay after its start time.
    """

    known = {block.id: block for block in blocks()}
    units: dict[str, int] = {}
    for action in actions:
        block = known.get(action.block_id)
        if block is None:
            raise InvalidPlan("That generation block is not set up in WGDSS")
        if action.units < 1:
            raise InvalidPlan("Choose at least one unit")
        units[block.id] = units.get(block.id, 0) + action.units
        if units[block.id] > block.available_units:
            raise InvalidPlan(f"{block.label} has only {block.available_units} units to start")
        if action in already_shared:
            continue
        if action.start_at < now - timedelta(minutes=5):
            raise InvalidPlan("The start time has already passed")
        if action.start_at > now + timedelta(hours=24):
            raise InvalidPlan("Plan starts within the next 24 hours")


def evaluate(situation: Situation, actions: list[Action]) -> Evaluation:
    known = {block.id: block for block in blocks()}
    headroom = (
        None
        if situation.available_mw is None
        else max(0.0, situation.available_mw - situation.online_mw)
    )
    planned, problems, counted_mw = [], [], 0.0
    for action in sorted(actions, key=lambda item: item.start_at):
        block = known.get(action.block_id)
        if block is None:
            problems.append("The plan uses a generation block that is no longer set up")
            continue
        size = block.unit_mw * action.units
        online_at = action.start_at + timedelta(minutes=block.lead_minutes)
        if online_at <= situation.online_observed_at:
            # SCADA's online capacity should already include it. Counting it
            # again would hide a shortage.
            status, counted = "CHECK", False
        else:
            status = "STARTING" if action.start_at <= situation.now else "PLANNED"
            counted = headroom is None or counted_mw + size <= headroom + 1e-6
            if not counted:
                problems.append(
                    f"{block.label} is not counted: only {headroom:.0f} MW more is available"
                )
        if counted:
            counted_mw += size
        planned.append(PlannedAction(action, block.label, size, online_at, status, counted))
    capacity = np.array(
        [
            situation.online_mw
            + sum(
                item.total_mw
                for item in planned
                if item.counted and item.online_at <= max(point.target_hour, situation.now)
            )
            for point in situation.forecast.points
        ]
    )
    chances = situation.chances(capacity)
    watch = settings.CAPACITY_RISK_WATCH_PROBABILITY_THRESHOLD
    short = np.where(chances >= watch, situation.needed(watch) - capacity, 0.0)
    return Evaluation(
        actions=tuple(planned),
        hours=tuple(
            PlanHour(
                point.target_hour,
                point.expected_mw,
                round(float(mw), 1),
                round(float(mw) - situation.reserve_mw - point.expected_mw, 1),
                round(100 * float(chance), 1),
                risk_level(float(chance)),
            )
            for point, mw, chance in zip(situation.forecast.points, capacity, chances, strict=True)
        ),
        highest_chance_percent=round(100 * float(chances.max()), 1),
        short_by_mw=round(max(0.0, float(short.max())), 1),
        problems=tuple(dict.fromkeys(problems)),
    )


def suggest(situation: Situation) -> list[Action]:
    """The smallest set of starts that brings every hour below the watch level.

    When nothing can, the set that leaves the fewest risky hours. Starts are as
    late as the first risky hour allows.
    """

    watch = settings.CAPACITY_RISK_WATCH_PROBABILITY_THRESHOLD
    before = evaluate(situation, [])
    risky = [hour for hour in before.hours if hour.chance_short_percent >= 100 * watch]
    if not risky:
        return []
    needed_by = risky[0].target_hour
    usable = [block for block in blocks() if block.available_units > 0]
    options, combinations = [], 1
    for block in usable:
        if combinations * (block.available_units + 1) > MAX_COMBINATIONS:
            break
        combinations *= block.available_units + 1
        options.append(range(block.available_units + 1))
    best: tuple[tuple, list[Action]] | None = None
    for counts in product(*options):
        if not any(counts):
            continue
        actions = [
            Action(
                block.id,
                units,
                max(situation.now, needed_by - timedelta(minutes=block.lead_minutes)),
            )
            for block, units in zip(usable, counts, strict=False)
            if units
        ]
        result = evaluate(situation, actions)
        if result.problems:
            continue
        still = sum(hour.chance_short_percent >= 100 * watch for hour in result.hours)
        total = sum(item.total_mw for item in result.actions)
        area = sum(hour.chance_short_percent for hour in result.hours)
        score = (0, total, sum(counts), area) if still == 0 else (1, still, area, total)
        if best is None or score < best[0]:
            best = (score, actions)
    if best is None:
        return []
    improved = sum(h.chance_short_percent for h in evaluate(situation, best[1]).hours)
    return best[1] if improved < sum(h.chance_short_percent for h in before.hours) - 0.1 else []


class PlanStore:
    def __init__(self, session_factory=SessionLocal) -> None:
        self.session_factory = session_factory

    def current(self) -> SavedPlan | None:
        with self.session_factory() as session:
            return session.scalar(select(SavedPlan).order_by(SavedPlan.id.desc()).limit(1))

    def between(self, start: datetime, end: datetime) -> list[SavedPlan]:
        with self.session_factory() as session:
            return list(
                session.scalars(
                    select(SavedPlan)
                    .where(SavedPlan.saved_at >= start, SavedPlan.saved_at < end)
                    .order_by(SavedPlan.id)
                )
            )

    def save(
        self, replaces: int, actions: list[Action], author: str, note: str, now: datetime
    ) -> SavedPlan:
        """Save a new version. Fails if someone else saved one first."""

        current = self.current()
        if (current.id if current else 0) != replaces:
            raise PlanChanged("Someone else changed the plan. Review it before saving yours")
        plan = SavedPlan(
            replaces=replaces,
            saved_at=now,
            author=author,
            note=note,
            actions=json.dumps(
                [
                    {
                        "block_id": item.block_id,
                        "units": item.units,
                        "start_at": item.start_at.isoformat(),
                    }
                    for item in actions
                ]
            ),
        )
        try:
            with self.session_factory.begin() as session:
                session.add(plan)
        except IntegrityError:
            raise PlanChanged(
                "Someone else changed the plan. Review it before saving yours"
            ) from None
        return plan


def actions_of(plan: SavedPlan | None) -> list[Action]:
    if plan is None:
        return []
    return [
        Action(item["block_id"], item["units"], datetime.fromisoformat(item["start_at"]))
        for item in json.loads(plan.actions)
    ]


def still_relevant(actions: list[Action], now: datetime) -> list[Action]:
    """Drop starts whose capacity has been due for over two hours."""

    lead = {block.id: block.lead_minutes for block in blocks()}
    return [
        item
        for item in actions
        if item.start_at + timedelta(minutes=lead.get(item.block_id, 0)) > now - 2 * HOUR
    ]
