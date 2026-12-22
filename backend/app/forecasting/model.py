"""The demand model: an average of ridge regression and a support-vector model.

Both predict the departure from usual demand. Fitted models hold plain numeric
arrays, so they load without executing stored code.
"""

from __future__ import annotations

from dataclasses import dataclass, fields

import numpy as np

from app.forecasting.features import Features

RIDGE_ALPHA = 30.0
SVR_C = 150.0
SVR_EPSILON = 3.0
SVR_GAMMA = 0.3
CLIP = 6.0  # keeps an extraordinary input from producing an extraordinary answer


@dataclass
class GapModel:
    fill: np.ndarray
    fill_by_hour: np.ndarray
    centre: np.ndarray
    scale: np.ndarray
    coefficients: np.ndarray
    intercept: np.ndarray
    # Empty when only the ridge part is used.
    support: np.ndarray
    dual: np.ndarray
    offset: np.ndarray

    @classmethod
    def fit(cls, features: Features, demand: np.ndarray, rows: np.ndarray, *, full: bool = True):
        from sklearn.linear_model import Ridge
        from sklearn.svm import SVR

        rows = rows & np.isfinite(demand) & np.isfinite(features.anchor)
        target = (demand - features.anchor)[rows]
        fill = _median(features.numbers[rows])
        fill_by_hour = _median(features.by_hour[rows])
        design = _design(features, fill, fill_by_hour)[rows]
        centre, scale = design.mean(0), design.std(0) + 1e-6
        design = np.clip((design - centre) / scale, -CLIP, CLIP)
        ridge = Ridge(alpha=RIDGE_ALPHA).fit(design, target)
        support, dual, offset = np.zeros((0, 0)), np.zeros(0), np.zeros(1)
        if full:
            width = _core_width(features)
            svr = SVR(C=SVR_C, epsilon=SVR_EPSILON, gamma=SVR_GAMMA / width).fit(
                design[:, :width], target
            )
            support, dual, offset = svr.support_vectors_, svr.dual_coef_[0], svr.intercept_
        arrays = (fill, fill_by_hour, centre, scale, ridge.coef_, np.array([ridge.intercept_]),
                  support, dual, offset)
        return cls(*(np.asarray(item, np.float32) for item in arrays))

    def predict(self, features: Features, rows: np.ndarray) -> np.ndarray:
        design = _design(features, self.fill, self.fill_by_hour)[rows]
        design = np.clip((design - self.centre) / self.scale, -CLIP, CLIP)
        change = design @ self.coefficients + self.intercept[0]
        if len(self.dual):
            core = design[:, : self.support.shape[1]]
            distance = (
                (core**2).sum(1)[:, None] + (self.support**2).sum(1)[None] - 2 * core @ self.support.T
            )
            kernel = np.exp(-SVR_GAMMA / self.support.shape[1] * np.maximum(distance, 0))
            change = (change + kernel @ self.dual + self.offset[0]) / 2
        return np.maximum(features.anchor[rows] + change, 0.0)

    def arrays(self) -> dict[str, np.ndarray]:
        return {item.name: getattr(self, item.name) for item in fields(self)}


def _core_width(features: Features) -> int:
    return features.numbers.shape[1] + 24 + 7


def _median(values: np.ndarray) -> np.ndarray:
    known = [column[np.isfinite(column)] for column in values.T]
    return np.array([np.median(column) if len(column) else 0.0 for column in known])


def _design(features: Features, fill: np.ndarray, fill_by_hour: np.ndarray) -> np.ndarray:
    numbers = np.where(np.isfinite(features.numbers), features.numbers, fill)
    by_hour = np.where(np.isfinite(features.by_hour), features.by_hour, fill_by_hour)
    hours = np.eye(24)[features.hour_of_day]
    return np.hstack(
        [
            numbers,
            hours,
            np.eye(7)[features.weekday],
            *(hours * column[:, None] for column in by_hour.T),
        ]
    )


# -- error distribution ----------------------------------------------------

LEVELS = np.linspace(0.005, 0.995, 199)


@dataclass
class Uncertainty:
    """Errors seen in testing, scaled by how hard each hour of day is."""

    spread: np.ndarray  # typical absolute error by local hour, MW
    quantiles: np.ndarray  # scaled error at each of LEVELS

    @classmethod
    def learn(cls, errors: np.ndarray, hour_of_day: np.ndarray) -> "Uncertainty":
        """``errors`` are actual minus forecast, from hours the model had not seen."""

        overall = max(float(np.abs(errors).mean()), 1.0)
        by_hour = np.array(
            [
                np.abs(errors[hour_of_day == hour]).sum() + 20 * overall
                for hour in range(24)
            ]
        ) / np.array([(hour_of_day == hour).sum() + 20 for hour in range(24)])
        spread = (np.roll(by_hour, 1) + 2 * by_hour + np.roll(by_hour, -1)) / 4
        return cls(
            spread.astype(np.float32),
            np.quantile(errors / spread[hour_of_day], LEVELS).astype(np.float32),
        )

    def value(self, expected: float, spread: float, level: float) -> float:
        return max(0.0, expected + spread * float(np.interp(level, LEVELS, self.quantiles)))

    def chance_above(self, expected: float, spread: float, limit: float) -> float:
        """Probability that demand exceeds ``limit``, held within 0.5% to 99.5%."""

        return 1.0 - float(np.interp((limit - expected) / spread, self.quantiles, LEVELS))
