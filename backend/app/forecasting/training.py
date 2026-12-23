"""Test, train and compare demand models.

Testing always moves forward in time: each block of days is predicted by a model
fitted only on the days before it.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from datetime import datetime

import numpy as np

from app.forecasting.dataset import HOUR, Frame
from app.forecasting.features import features_for, mean_of, shift
from app.forecasting.model import GapModel, Uncertainty
from app.forecasting.weather import POINTS, hand_set_weights

logger = logging.getLogger(__name__)

HORIZON_HOURS = 24
MAX_DELAY_HOURS = 3
# Target up to 24 hours ahead, newest complete hour normally one behind.
MAX_GAP = HORIZON_HOURS + 1 + MAX_DELAY_HOURS
WEATHER, NO_WEATHER = "weather", "no_weather"
FOLDS = 4
FOLD_HOURS = 24 * 28
# Model features look back this far before they mean much.
WARM_UP_HOURS = 24 * 21
MIN_TRAINING_HOURS = 24 * 49
MIN_IMPROVEMENT = 0.02
COMPARE_GAPS = (2, 4, 7, 13)
MIN_COMPARE_DAYS = 6


class NotEnoughHistory(RuntimeError):
    pass


@dataclass
class GapFit:
    # "model", or "usual" when the model did not clearly beat simple rules.
    method: str
    # Share of the current departure from usual that still remains at this gap.
    carry: float
    uncertainty: Uncertainty
    model: GapModel | None
    metrics: dict[str, float]


@dataclass
class Bundle:
    version: str
    trained_from: datetime
    trained_through: datetime
    weights: dict[str, float]
    fits: dict[tuple[str, int], GapFit]
    notes: dict[str, object] = field(default_factory=dict)
    # Learned from simulator readings, so never usable on real ones.
    simulated: bool = False

    def predict(self, frame: Frame, gap: int, rows: np.ndarray, *, with_weather: bool) -> np.ndarray:
        fit = self.fits[WEATHER if with_weather else NO_WEATHER, gap]
        features = features_for(frame, gap, with_weather=with_weather)
        if fit.method == "model" and fit.model is not None:
            return fit.model.predict(features, rows)
        return simple_rule(features, fit.carry)[rows]


def simple_rule(features, carry: float) -> np.ndarray:
    """Usual demand plus what remains of the current departure from it."""

    unusual = features.numbers[:, features.names.index("unusual_0")]
    return np.maximum(features.anchor + carry * np.nan_to_num(unusual), 0)


def _carry(features, demand: np.ndarray, rows: np.ndarray) -> float:
    unusual = features.numbers[:, features.names.index("unusual_0")]
    rows = rows & np.isfinite(unusual) & np.isfinite(demand) & np.isfinite(features.anchor)
    x, y = unusual[rows], (demand - features.anchor)[rows]
    return float(np.clip((x @ y) / max(float(x @ x), 1e-9), 0, 1))


@dataclass
class Trial:
    """Predictions for hours the predicting model had never seen."""

    index: np.ndarray
    actual: np.ndarray
    predicted: np.ndarray
    simple: np.ndarray
    last_week: np.ndarray


def test_forward(
    frame: Frame, gap: int, blocks: list[tuple[int, int]], *, with_weather: bool, full: bool
) -> Trial:
    features = features_for(frame, gap, with_weather=with_weather)
    position = np.arange(len(frame))
    last_week = shift(frame.demand, 168)
    last_week = np.where(np.isfinite(last_week), last_week, features.anchor)
    usable = (
        np.isfinite(frame.demand)
        & np.isfinite(features.anchor)
        & np.isfinite(shift(frame.demand, gap))
        & (position >= WARM_UP_HOURS)
    )
    parts = []
    for start, end in blocks:
        past = usable & (position < start)
        block = usable & (position >= start + gap) & (position < end)
        if not block.any() or past.sum() < 24 * 14:
            continue
        model = GapModel.fit(features, frame.demand, past, full=full)
        simple = simple_rule(features, _carry(features, frame.demand, past))
        parts.append(
            (
                np.flatnonzero(block),
                frame.demand[block],
                model.predict(features, block),
                simple[block],
                last_week[block],
            )
        )
    if not parts:
        raise NotEnoughHistory("Not enough demand history to test a model")
    return Trial(*(np.concatenate(items) for items in zip(*parts, strict=True)))


def recent_blocks(frame: Frame, folds: int = FOLDS, hours: int = FOLD_HOURS) -> list[tuple[int, int]]:
    """The newest test blocks that still leave enough history before the first."""

    end = len(frame)
    room = end - WARM_UP_HOURS - MIN_TRAINING_HOURS
    if room < 24 * 7:
        raise NotEnoughHistory("At least eleven weeks of hourly demand are needed")
    hours = min(hours, room // folds)
    return [(end - (k + 1) * hours, end - k * hours) for k in reversed(range(folds))]


def mae(actual: np.ndarray, predicted: np.ndarray) -> float:
    return float(np.abs(actual - predicted).mean())


def tested_gap(frame: Frame, gap: int, blocks) -> int:
    """The gap to test at, so that tests only use hours known in time.

    Imported hours blur into the next one, which would make the shortest gaps
    look better than they are. Testing one hour further back avoids that, and is
    slightly stricter than live use. The fitted model still uses the newest hour:
    in simulation that lost nothing on clean live readings.
    """

    tested = np.concatenate([frame.blurred[start:end] for start, end in blocks])
    return gap + 1 if tested.mean() > 0.1 else gap


def _fit_gap(frame: Frame, gap: int, blocks, with_weather: bool) -> GapFit:
    trial = test_forward(
        frame,
        tested_gap(frame, gap, blocks),
        blocks,
        with_weather=with_weather,
        full=with_weather,
    )
    errors = {
        "model": mae(trial.actual, trial.predicted),
        "simple_rule": mae(trial.actual, trial.simple),
        "last_week": mae(trial.actual, trial.last_week),
    }
    # The simple rule is what would be used instead, so it is the one to beat.
    wins = errors["model"] < (1 - MIN_IMPROVEMENT) * errors["simple_rule"]
    chosen = trial.predicted if wins else trial.simple
    features = features_for(frame, gap, with_weather=with_weather)
    usable = np.arange(len(frame)) >= WARM_UP_HOURS
    return GapFit(
        method="model" if wins else "usual",
        carry=_carry(features, frame.demand, usable),
        uncertainty=Uncertainty.learn(trial.actual - chosen, frame.hour_of_day[trial.index]),
        model=(
            GapModel.fit(
                features,
                frame.demand,
                usable & np.isfinite(shift(frame.demand, gap)),
                full=with_weather,
            )
            if wins
            else None
        ),
        metrics={**errors, "hours_tested": float(len(trial.actual))},
    )


def train(frame: Frame, version: str, gaps=range(1, MAX_GAP + 1), workers: int = 4) -> Bundle:
    """Fit every gap, with a second set of models for when weather is missing."""

    blocks = recent_blocks(frame)
    # The weather model needs weather for most of the training period.
    variants = [NO_WEATHER]
    if frame.has_weather[WARM_UP_HOURS:].mean() > 0.9:
        variants.insert(0, WEATHER)
    jobs = [(variant, gap) for variant in variants for gap in gaps]
    with ThreadPoolExecutor(workers) as pool:
        fits = list(pool.map(lambda job: _fit_gap(frame, job[1], blocks, job[0] == WEATHER), jobs))
    known = np.flatnonzero(np.isfinite(frame.demand))
    return Bundle(
        version=version,
        trained_from=frame.hour(int(known[0])),
        trained_through=frame.hour(int(known[-1])) + HOUR,
        weights=dict(frame.weights),
        fits=dict(zip(jobs, fits, strict=True)),
    )


# -- map weights -----------------------------------------------------------


def learn_weights(frame: Frame, rows: np.ndarray) -> dict[str, float]:
    """Point weights whose warmth best explains unusual demand.

    Neighbouring points warm up together, so demand alone cannot separate them.
    The hand-set weights hold the answer in place unless the data disagrees.
    """

    from scipy.optimize import minimize

    warmth = frame.weather["temperature_c"]
    warmer = np.stack([row - mean_of(shift(row, 24 * d) for d in range(1, 8)) for row in warmth])
    unusual = frame.demand - mean_of(shift(frame.demand, 24 * d) for d in range(1, 8))
    rows = (
        rows & np.isfinite(warmer).all(0) & np.isfinite(unusual) & (frame.holiday == 0)
        & (frame.hour_of_day >= 8)
    )
    x, y = warmer[:, rows].T, unusual[rows]
    prior = np.array([hand_set_weights()[point.id] for point in POINTS])

    def loss(weights):
        signal = x @ weights
        slope = (signal @ y) / max(signal @ signal, 1e-9)
        return ((y - slope * signal) ** 2).mean() / y.var() + 0.3 * ((weights - prior) ** 2).sum()

    found = minimize(
        loss,
        prior,
        bounds=[(0, 1)] * len(prior),
        constraints={"type": "eq", "fun": lambda weights: weights.sum() - 1},
        method="SLSQP",
    ).x
    found = np.maximum(found, 0) / np.maximum(found, 0).sum()
    return {point.id: round(float(value), 4) for point, value in zip(POINTS, found, strict=True)}


def choose_weights(frame: Frame) -> tuple[dict[str, float], dict[str, object]]:
    """Keep the hand-set weights unless learned ones forecast clearly better."""

    current = hand_set_weights()
    blocks = recent_blocks(frame)
    before = np.arange(len(frame)) < blocks[0][0]
    if frame.has_weather[WARM_UP_HOURS:].mean() <= 0.9:
        return current, {"source": "hand_set", "reason": "Not enough weather history to test"}

    def error(weights: dict[str, float]) -> float:
        trial_frame = replace(frame, weights=weights)
        return float(
            np.mean(
                [
                    mae(t.actual, t.predicted)
                    for t in (
                        test_forward(trial_frame, gap, blocks, with_weather=True, full=False)
                        for gap in COMPARE_GAPS
                    )
                ]
            )
        )

    learned_weights = learn_weights(frame, before)
    base, learned = error(current), error(learned_weights)
    evidence = {"hand_set_mae": round(base, 3), "learned_mae": round(learned, 3)}
    if learned < base * (1 - MIN_IMPROVEMENT):
        # Kept exactly as tested. Relearning them on the test weeks would let
        # the error range see its own answers.
        return learned_weights, {"source": "learned", **evidence}
    return current, {
        "source": "hand_set",
        "reason": "Learned weights did not forecast clearly better",
        **evidence,
    }


# -- comparing a new model with the active one -----------------------------


def challenge(frame: Frame, active: Bundle, days: int = 14) -> dict[str, object]:
    """Would retraining have beaten the active model on the newest days?

    The candidate goes through the whole routine, weights and fallback rules
    included, on the data before those days. Each model then predicts as it
    would in service. Days the active model was trained on are left out: it
    would win them unfairly and never be replaced.
    """

    split = max(len(frame) - 24 * days, frame.index(active.trained_through))
    unseen_days = (len(frame) - split) / 24
    if unseen_days < MIN_COMPARE_DAYS:
        return {"promote": False, "reason": "Too soon to compare with the active model"}
    earlier = frame.before(split)
    earlier.weights, _ = choose_weights(earlier)
    candidate = train(earlier, "candidate", gaps=COMPARE_GAPS)
    rows = (np.arange(len(frame)) >= split) & np.isfinite(frame.demand)

    def predictions(bundle: Bundle, gap: int) -> np.ndarray:
        seen = replace(frame, weights=bundle.weights)
        result = bundle.predict(seen, gap, rows, with_weather=False)
        if (WEATHER, gap) in bundle.fits:
            covered = frame.has_weather[rows]
            result = np.where(
                covered, bundle.predict(seen, gap, rows, with_weather=True), result
            )
        return result

    new_errors, old_errors = [], []
    for gap in COMPARE_GAPS:
        new, old = predictions(candidate, gap), predictions(active, gap)
        both = np.isfinite(new) & np.isfinite(old) & np.isfinite(shift(frame.demand, gap)[rows])
        if not both.any():
            raise NotEnoughHistory("Not enough recent demand to compare models")
        new_errors.append(mae(frame.demand[rows][both], new[both]))
        old_errors.append(mae(frame.demand[rows][both], old[both]))
    new_error, old_error = float(np.mean(new_errors)), float(np.mean(old_errors))
    return {
        "promote": new_error <= old_error,
        "challenger_mae": round(new_error, 3),
        "active_mae": round(old_error, 3),
        "days": round(unseen_days, 1),
        "compared_through": (frame.hour(len(frame) - 1) + HOUR).isoformat(),
    }
