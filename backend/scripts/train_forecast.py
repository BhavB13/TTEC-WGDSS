"""Train the demand model, or return to the previous one.

    python scripts/train_forecast.py
    python scripts/train_forecast.py --rollback
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.forecasting.registry import ModelRegistry
from app.forecasting.retrain import retrain
from app.forecasting.weather import WeatherStore
from app.telemetry.store import TelemetryStore


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rollback", action="store_true")
    args = parser.parse_args()
    registry = ModelRegistry()
    if args.rollback:
        print("Active model:", registry.rollback())
        return
    print(json.dumps(retrain(TelemetryStore(), WeatherStore(), registry), indent=1))


if __name__ == "__main__":
    main()
