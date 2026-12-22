"""Trained models on disk, with one-step rollback.

A model is a ``.npz`` of plain numbers plus a ``.json`` description holding its
checksum. Loading never runs stored code.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import numpy as np

from app.core.config import settings
from app.forecasting.model import GapModel, Uncertainty
from app.forecasting.training import MAX_GAP, NO_WEATHER, Bundle, GapFit

FORMAT = 1
VERSION_FORMAT = "%Y%m%dT%H%M%SZ"
LOCK_WAIT_SECONDS = 5
LOCK_STALE_SECONDS = 60
_VERSION = re.compile(r"[A-Za-z0-9._-]{1,64}")


class NoModel(RuntimeError):
    pass


class ModelRegistry:
    def __init__(self, directory: str | Path | None = None) -> None:
        self.directory = Path(directory or settings.FORECAST_MODEL_DIR)
        self._loaded: dict[str, Bundle] = {}
        self._cache_lock = threading.Lock()

    def save(self, bundle: Bundle) -> None:
        self._name(bundle.version)
        self.directory.mkdir(parents=True, exist_ok=True)
        arrays: dict[str, np.ndarray] = {}
        fits = []
        for (variant, gap), fit in bundle.fits.items():
            key = f"{variant}.{gap}"
            arrays[f"{key}.spread"] = fit.uncertainty.spread
            arrays[f"{key}.quantiles"] = fit.uncertainty.quantiles
            if fit.model is not None:
                arrays.update({f"{key}.{name}": v for name, v in fit.model.arrays().items()})
            fits.append(
                {
                    "variant": variant,
                    "gap": gap,
                    "method": fit.method,
                    "carry": fit.carry,
                    "metrics": fit.metrics,
                }
            )
        buffer = io.BytesIO()
        np.savez_compressed(buffer, **arrays)
        data = buffer.getvalue()
        _write(self.directory / f"{bundle.version}.npz", data)
        description = {
            "format": FORMAT,
            "version": bundle.version,
            "simulated": bundle.simulated,
            "trained_from": bundle.trained_from.isoformat(),
            "trained_through": bundle.trained_through.isoformat(),
            "weights": bundle.weights,
            "notes": bundle.notes,
            "fits": fits,
        }
        description["sha256"] = _checksum(description, data)
        _write(
            self.directory / f"{bundle.version}.json",
            json.dumps(description, indent=1).encode(),
        )

    def load(self, version: str) -> Bundle:
        """Read a model from disk and check it."""

        name = self._name(version)
        try:
            description = json.loads((self.directory / f"{name}.json").read_text("utf-8"))
            data = (self.directory / f"{name}.npz").read_bytes()
        except FileNotFoundError:
            raise NoModel(f"Forecast model {name} is missing") from None
        except (OSError, ValueError):
            raise NoModel(f"Forecast model {name} cannot be read") from None
        if not isinstance(description, dict) or description.get("format") != FORMAT:
            raise NoModel(f"Forecast model {name} was made by another WGDSS version")
        if description.pop("sha256", None) != _checksum(description, data):
            raise NoModel(f"Forecast model {name} is damaged")
        fits = {}
        with np.load(io.BytesIO(data), allow_pickle=False) as arrays:
            for item in description["fits"]:
                key = f"{item['variant']}.{item['gap']}"
                model = (
                    GapModel(
                        **{
                            field: arrays[f"{key}.{field}"]
                            for field in GapModel.__dataclass_fields__
                        }
                    )
                    if f"{key}.coefficients" in arrays
                    else None
                )
                fits[item["variant"], item["gap"]] = GapFit(
                    method=item["method"],
                    carry=item["carry"],
                    uncertainty=Uncertainty(arrays[f"{key}.spread"], arrays[f"{key}.quantiles"]),
                    model=model,
                    metrics=item["metrics"],
                )
        return Bundle(
            version=description["version"],
            trained_from=datetime.fromisoformat(description["trained_from"]),
            trained_through=datetime.fromisoformat(description["trained_through"]),
            weights=description["weights"],
            fits=fits,
            notes=description["notes"],
            simulated=description["simulated"],
        )

    def activate(self, version: str) -> None:
        _require_complete(self.load(version))
        with self._exclusive():
            current = self._pointer()
            if current.get("active") != version:
                self._point(version, current.get("active"))

    def rollback(self) -> str:
        with self._exclusive():
            current = self._pointer()
            previous = current.get("previous")
            if not previous:
                raise NoModel("There is no earlier forecast model to return to")
            _require_complete(self.load(previous))
            self._point(previous, current["active"])
        return previous

    @contextmanager
    def _exclusive(self):
        """One change of the active model at a time, across processes too."""

        self.directory.mkdir(parents=True, exist_ok=True)
        lock = self.directory / "active.lock"
        deadline = time.monotonic() + LOCK_WAIT_SECONDS
        while True:
            try:
                os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
                break
            except (FileExistsError, PermissionError):
                if _age(lock) > LOCK_STALE_SECONDS:
                    lock.unlink(missing_ok=True)  # left behind by a crash
                elif time.monotonic() > deadline:
                    raise NoModel("Another change of forecast model is in progress") from None
                else:
                    time.sleep(0.05)
        try:
            yield
        finally:
            lock.unlink(missing_ok=True)

    def active(self) -> Bundle:
        version = self._pointer().get("active")
        if not version:
            raise NoModel("No forecast model has been trained yet")
        return self.get(version)

    def get(self, version: str) -> Bundle:
        """Like ``load``, but keeps the last few models in memory."""

        with self._cache_lock:
            bundle = self._loaded.get(version)
            if bundle is None:
                bundle = self.load(version)
                self._loaded = {**dict(list(self._loaded.items())[-2:]), version: bundle}
            return bundle

    def versions(self) -> list[str]:
        return sorted(
            path.stem for path in self.directory.glob("*.json") if path.name != "active.json"
        )

    def newest(self) -> datetime | None:
        """When a model was last trained, whether or not it was promoted."""

        stamps = []
        for version in self.versions():
            try:
                stamps.append(datetime.strptime(version, VERSION_FORMAT))
            except ValueError:
                continue
        return max(stamps, default=None)

    def prune(self, keep: int = 6) -> None:
        """Delete old models, never the active or previous one."""

        pointer = self._pointer()
        protected = {pointer.get("active"), pointer.get("previous")}
        for version in self.versions()[:-keep]:
            if version not in protected:
                for suffix in (".json", ".npz"):
                    (self.directory / (version + suffix)).unlink(missing_ok=True)

    def _pointer(self) -> dict[str, str | None]:
        try:
            return json.loads((self.directory / "active.json").read_text("utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            raise NoModel("The record of the active forecast model cannot be read") from None

    def _point(self, active: str, previous: str | None) -> None:
        _write(
            self.directory / "active.json",
            json.dumps({"active": active, "previous": previous}).encode(),
        )

    @staticmethod
    def _name(version: str) -> str:
        if not _VERSION.fullmatch(version):
            raise NoModel("Invalid forecast model name")
        return version


def _checksum(description: dict, data: bytes) -> str:
    """Covers the description too: weights and fallback rules change answers."""

    text = json.dumps(description, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode() + data).hexdigest()


def _require_complete(bundle: Bundle) -> None:
    variants = {variant for variant, _ in bundle.fits}
    complete = NO_WEATHER in variants and all(
        (variant, gap) in bundle.fits for variant in variants for gap in range(1, MAX_GAP + 1)
    )
    finite = all(
        np.isfinite(values).all()
        for fit in bundle.fits.values()
        for values in (
            fit.uncertainty.spread,
            fit.uncertainty.quantiles,
            *(fit.model.arrays().values() if fit.model else ()),
        )
    )
    if not complete or not finite:
        raise NoModel(f"Forecast model {bundle.version} is incomplete")


def _age(path: Path) -> float:
    try:
        return time.time() - path.stat().st_mtime
    except OSError:
        return 0.0


def _write(path: Path, data: bytes) -> None:
    """Replace the file in one step, so a crash cannot leave half a model."""

    temporary = path.with_name(f"{path.name}.{uuid4().hex}.tmp")
    temporary.write_bytes(data)
    os.replace(temporary, path)
